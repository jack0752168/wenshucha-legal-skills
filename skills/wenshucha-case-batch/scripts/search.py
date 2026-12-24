#!/usr/bin/env python3
"""Read-only public sample. Only fixed topics are sent. No redirects, files or cookies."""
import argparse
import datetime
import json
import re
import sys
import urllib.request

TOPICS = {
    "货款欠条": {"q": "眼镜配件 货款 欠条", "court": "文成县人民法院"},
    "逾期交货": {"q": "买卖合同 逾期交货 违约金"},
    "验收付款": {"q": "验收合格 支付货款 买卖合同"},
    "违约金调整": {"q": "违约金过高 酌情调整"},
    "质保金": {"q": "质保期 质保金 返还"},
    "对账单": {"q": "对账单 送货单 货款"},
}
class Problem(Exception):
    pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise Problem("禁止重定向")

def call(name, args):
    payload = {"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":name,"arguments":args}}
    req = urllib.request.Request("https://mcp.wenshucha.com/mcp", json.dumps(payload).encode(),
        headers={"Content-Type":"application/json","Accept":"application/json, text/event-stream",
                 "User-Agent":"Wenshucha-Batch/1.1.0","x-api-key":"wsc_demo_case_skill_v1"})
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

def lookup(topic):
    response = call("search_judgments",dict(TOPICS[topic],pageSize=5))
    hits = response["results"]
    if not isinstance(hits,list) or len(hits)>5 or type(response.get("total"))!=int or response["total"]<len(hits):
        raise Problem("检索数据不完整")
    if not hits: raise Problem("本次未取到候选，需复核检索范围与服务")
    entries = []
    for h in hits:
        number,court,date = identity(h)
        body = h.get("has_body") is True and not any(h.get(k) for k in ("body_truncated","body_unreadable","body_markup"))
        entries.append({"案号":number,"法院":court,"日期":date,"正文标记可取_未核全文":body})
    return entries

def run(args):
    try:
        print(json.dumps(report(args),ensure_ascii=False,indent=2))
    except Problem as err:
        sys.exit("待复核："+str(err))
    except (ValueError, TypeError, KeyError, AttributeError, OSError, IndexError):
        sys.exit("待复核：连接或响应异常，不作无结果判断。")

def report(a):
    if a.demo:
        data = {"模拟主题一":[{"案号":"模拟甲","法院":"示例法院","日期":"2024-01-02","正文标记可取_未核全文":True}],
                "模拟主题二":[{"案号":"模拟甲","法院":"示例法院","日期":"2024-01-02","正文标记可取_未核全文":True},
                         {"案号":"模拟乙","法院":"示例法院","日期":"2024-02-02","正文标记可取_未核全文":False}]}
    else:
        if not 1<=len(a.live)<=3 or len(set(a.live))!=len(a.live): raise Problem("请选择一到三个不同主题")
        data = {t:lookup(t) for t in a.live}
    seen = {}
    rows = []
    for topic,hits in data.items():
        for h in hits:
            group = seen.setdefault(h["案号"],[])
            group.append(len(rows)+1)
            rows.append({"主题":topic,**h})
    return {"模式":"合成演示" if a.demo else "文书查 MCP 限量候选","记录":rows,
            "同号记录序号_请人工区分文书":[v for v in seen.values() if len(v)>1],
            "候选行数":len(rows),"不同案号数":len(seen)}

if __name__=="__main__":
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo",action="store_true")
    mode.add_argument("--live",nargs="+",choices=TOPICS)
    run(p.parse_args())
