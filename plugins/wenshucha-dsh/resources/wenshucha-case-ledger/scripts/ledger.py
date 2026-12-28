#!/usr/bin/env python3
"""Read-only public sample. Only explicitly selected case numbers are sent. No redirects, files or cookies."""
import argparse, csv, io, unicodedata
from pathlib import Path
from collections import defaultdict
import datetime
import json
import re
import sys
import urllib.request


class Problem(Exception):
    pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise Problem("禁止重定向")

def call(name, args):
    payload = {"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":name,"arguments":args}}
    req = urllib.request.Request("https://mcp.wenshucha.com/mcp", json.dumps(payload).encode(),
        headers={"Content-Type":"application/json","Accept":"application/json, text/event-stream",
                 "User-Agent":"Wenshucha-Ledger/1.1.0","x-api-key":"wsc_demo_case_skill_v1"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=25) as response:
        raw = response.read(2000001)
    if len(raw)>2000000: raise Problem("响应过大")
    rpc = json.loads(raw)
    if rpc.get("jsonrpc")!="2.0" or rpc.get("id")!=1 or "error" in rpc: raise Problem("服务未确认")
    r = rpc["result"]
    if r.get("isError") or len(r["content"])!=1: raise Problem("服务或额度暂不可用")
    data = json.loads(r["content"][0]["text"])
    if not isinstance(data,dict) or "error" in data: raise Problem("数据未确认")
    return data

def identity(x):
    number,court,date = (x[k] for k in ("caseNo","court","date"))
    if not re.fullmatch(r"[（(][0-9]{4}[)）][\u3400-\u9fff0-9A-Za-z\-]{2,40}号(?:之[一二三四五六七八九十\d]+)?",number):
        raise Problem("案号需复核")
    if not re.fullmatch(r"[\u3400-\u9fff0-9（）()]{2,48}法院",court):
        raise Problem("法院需复核")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",date) or datetime.date.fromisoformat(date)>datetime.date.today():
        raise Problem("日期需复核")
    return number,court,date

def run(args):
    try:
        print(json.dumps(report(args),ensure_ascii=False,indent=2))
    except Problem as err:
        sys.exit("待复核："+str(err))
    except (ValueError, TypeError, KeyError, AttributeError, OSError, IndexError):
        sys.exit("待复核：连接或响应异常，不作无结果判断。")

def key(s):
    s = unicodedata.normalize("NFKC",s.strip()).replace(" ","").replace("號","号")
    if not re.fullmatch(r"\((?:19|20)\d\d\)[京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤青藏川宁琼兵最][\u3400-\u9fff0-9A-Za-z\-]{1,24}\d{1,9}号(?:之[一二三四五六七八九十\d]+)?",s):
        return None
    if re.search(r"\d{10}",s): return None
    return s

SAMPLE = "(2024)浙0328民初3379号"

def read(path,required):
    path = Path(path)
    if (path.is_symlink() or path.suffix.lower()!=".csv" or not path.is_file()
            or path.stat().st_size>32*1024*1024):
        raise Problem("请选择本地 CSV，最大 32 MiB")
    csv.field_size_limit(4_000_000)
    try:
        with path.open(encoding="utf-8-sig",newline="") as f:
            reader = csv.DictReader(f,strict=True)
            fields = reader.fieldnames or []
            if not set(required)<=set(fields) or len(set(fields))!=len(fields):
                raise Problem("表头缺少必要列或有重复列")
            rows=[]
            for row in reader:
                if len(rows)>=5000 or None in row or None in row.values(): raise Problem("列数不符或超过五千条")
                rows.append(row)
            if not rows: raise Problem("样本为空")
            return rows
    except csv.Error:
        raise Problem("CSV 格式异常")

def reconcile(rows, refs):
    index = defaultdict(list)
    positions = defaultdict(list)
    result = []
    bad_ref = 0
    for r in refs:
        k = key(r["案号"])
        if k: index[k].append(r)
        else: bad_ref += 1
    for i,row in enumerate(rows,1):
        k = key(row["案号"])
        if k: positions[k].append(i)
    for i,row in enumerate(rows,1):
        k = key(row["案号"])
        out = {"记录序号":i}
        result.append(out)
        if not k: out["状态"]="格式待核";continue
        if len(positions[k])>1: out["状态"]="台账同号";continue
        if not index[k]: out["状态"]="未匹配，不能判定不存在";continue
        if len(index[k])!=1: out["状态"]="同号多条，人工核对";continue
        r = index[k][0]
        try:
            _,court,date = identity({"caseNo":k,"court":r["法院"],"date":r["裁判日期"]})
        except (Problem,TypeError,ValueError):
            out["状态"]="参考值待核";continue
        values = {"法院":court,"裁判日期":date}
        conflicts = [c for c,v in values.items() if row.get(c,"").strip() not in ("",v)]
        if conflicts:
            out.update({"状态":"字段冲突","冲突列":conflicts})
        else:
            diff = {c:v for c,v in values.items() if not row.get(c,"").strip()}
            out.update({"状态":"建议补全" if diff else "一致","建议值":diff})
    return {"参考表无效案号数":bad_ref,"结果":result}

def report(a):
    if a.demo:
        ref = [{"案号":"(2023)京0101民初000001号","法院":"示例人民法院","裁判日期":"2024-01-02"}]
        rows = [{"案号":"（2023）京0101民初000001号"},{"案号":"(2023)京0101民初000002号"},
                {"案号":"(2023)京0101民初000002号"},{"案号":"格式异常"}]
        return {"模式":"合成演示，编号虚构",**reconcile(rows,ref)}
    if a.local:
        return {"模式":"本地参考表比对",**reconcile(read(a.local[0],["案号"]),read(a.local[1],["案号","法院","裁判日期"]))}
    numbers = [key(v) for v in a.live]
    if len(numbers)>5 or not all(numbers): raise Problem("限一至五个格式受支持的公开案号")
    refs = []
    for k in dict.fromkeys(numbers):
        obj = call("verify_case_number",{"caseNo":k})
        if obj.get("verdict")=="not_found": continue
        if obj.get("verdict")!="exists" or obj.get("caseNo")!=k: raise Problem("案号未确认")
        num,court,date = identity(obj)
        count = obj["records_with_this_case_number"]
        if type(count)!=int or count<1: raise Problem("同号记录数不明")
        refs.extend([{"案号":num,"法院":court,"裁判日期":date}]*min(2,count))
    return {"模式":"文书查 MCP 按输入顺序核对",**reconcile([{"案号":k} for k in numbers],refs)}

if __name__=="__main__":
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo",action="store_true")
    mode.add_argument("--local",nargs=2,metavar=("LEDGER","REFERENCE"))
    mode.add_argument("--live",nargs="+")
    run(p.parse_args())
