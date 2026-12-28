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
                 "User-Agent":"Wenshucha-Citation/1.1.0","x-api-key":"wsc_demo_case_skill_v1"})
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

def folded(s):
    return re.sub(r"\s+","",unicodedata.normalize("NFKC",s))

QUOTE = "双方已对尚欠的货款金额及还款时间做了明确的结算和约定，本院予以确认。"

def check(rows,refs):
    index = defaultdict(list)
    for r in refs:
        k = key(r["案号"])
        if k: index[k].append(r["正文"])
    output = []
    for i,r in enumerate(rows,1):
        k,q = key(r["案号"]),r["引文"]
        item = {"记录序号":i}
        output.append(item)
        if not k or not 6<=len(folded(q))<=360:
            item["状态"]="案号格式或引文长度待核";continue
        texts = index[k]
        if len(texts)>1:
            item["状态"]="同号多份，需先确认文书";continue
        if not texts or not texts[0].strip():
            item["状态"]="无可比正文";continue
        b = texts[0]
        if q in b:
            pos = b.index(q)
            item.update({"状态":"逐字命中","首处字符范围":[pos+1,pos+len(q)],"不重叠命中次数":b.count(q)})
        elif folded(q) in folded(b):
            item["状态"]="统一格式后命中，非逐字一致"
        else:
            item["状态"]="给定正文未匹配，人工核查"
    return output

def online(number):
    d = call("get_judgment",{"caseNo":number,"max_chars":16000})
    if (d.get("found") is not True or d.get("caseNo")!=number or d.get("duplicate_records")!=1 or
        len(d["matches"])!=1 or d.get("body_available") is not True or d.get("body_truncated") is not False or
        d.get("body_unreadable") or d.get("body_markup")): raise Problem("未取到唯一完整正文")
    m,r = d["matches"][0],d["body_range"]
    body = m["body"]
    if (identity(m)[0]!=number or not isinstance(body,str) or not body.strip() or len(body)>16000 or
        r.get("offset")!=0 or r.get("has_more") is not False or
        r.get("returned_chars")!=len(body) or r.get("total_chars")!=len(body)):
        raise Problem("正文身份或范围不符")
    return [{"案号":number,"正文":body}]

def report(a):
    if a.demo:
        q = "本院认为交付证据不足。"
        k = "(2023)京0101民初000001号"
        rows = [{"案号":k,"引文":s} for s in (q,q.replace("认为","认为 "),"本院认为交付证据充分。")]
        return {"模式":"合成演示，编号虚构","模拟原句":q,"比对":check(rows,[{"案号":k,"正文":q}])}
    if a.local:
        return {"模式":"本地文本比对","比对":check(read(a.local[0],["案号","引文"]),read(a.local[1],["案号","正文"]))}
    if a.public_sample:
        number,rows = SAMPLE,[{"案号":SAMPLE,"引文":QUOTE}]
    else:
        number = key(a.live[0])
        rows = read(a.live[1],["案号","引文"])
        if not number or len(rows)>100 or any(key(r["案号"])!=number for r in rows):
            raise Problem("请选同一公开案号的引文，最多一百条")
    return {"模式":"文书查 MCP 仅发送案号，本地比对","比对":check(rows,online(number))}

if __name__=="__main__":
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo",action="store_true")
    mode.add_argument("--local",nargs=2,metavar=("QUOTES","TEXTS"))
    mode.add_argument("--live",nargs=2,metavar=("CASE","QUOTES"))
    mode.add_argument("--public-sample",action="store_true")
    run(p.parse_args())
