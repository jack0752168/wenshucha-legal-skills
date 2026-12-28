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
                 "User-Agent":"Wenshucha-Contract/1.1.0","x-api-key":"wsc_demo_case_skill_v1"})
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

def extract(body, demo=False):
    if not isinstance(body,str) or not body or "<" in body or "�" in body:
        raise Problem("正文需人工清洗")
    if body.count("本院认为")!=1 or body.count("判决如下")!=1:
        raise Problem("裁判段落不唯一，需人工定位")
    i,j = body.index("本院认为"),body.index("判决如下")
    end = body.find("。",j)
    if not i<j<end: raise Problem("段落顺序或主文待核")
    reasons,order = body[i:j],body[j:end+1]
    # Do not echo untrusted text. Only literal matches from fixed lists, and numeric tokens.
    phrases = ("双方已对尚欠的货款金额及还款时间做了明确的结算和约定，本院予以确认。",
               "本院予以支持","本院不予支持","违约金过高","酌情调整","验收合格","逾期交货",
               "质保期","对账单","送货单","欠条","证据不足","本院予以确认")
    literals = [{"原文片段":s,"起点":i+reasons.index(s)+1} for s in phrases if s in reasons]
    laws = []
    for m in re.finditer(r"《(中华人民共和国民法典|中华人民共和国民事诉讼法|中华人民共和国合同法|最高人民法院关于审理买卖合同纠纷案件适用法律问题的解释)》((?:第[一二三四五六七八九十百千万零〇0-9]{1,12}[条款项]、?){1,24})",reasons):
        laws.append({"文书提及_效力未核":m[0].rstrip("、"),"起点":i+m.start()+1})
    amounts = [{"数字原文":m[0],"起点":j+m.start()+1} for m in re.finditer(r"(?<![\d,.])\d{1,14}(?:,\d{3})*(?:\.\d+)?万?元",order)]
    return {"字符位置_从1开始_两端均含":{"本院认为":[i+1,j],"主文首句":[j+1,end+1]},
            "理由词句_仅供定位":literals[:10],"主文首句金额_性质待核":amounts[:10],
            "部分法条线索_不代表现行有效":laws[:10]}

def report(a):
    if a.demo:
        example = "模拟买卖纠纷。诉请支付5000元。本院认为，验收合格，扣除已付部分，尚欠货款。本院予以支持。判决如下：支付货款3000元。"
        return {"模式":"合成演示，无真实案号","模拟原文":example,**extract(example)}
    hits = lookup(a.live)
    choices = [x for x in hits if x["正文标记可取_未核全文"]]
    if not choices: raise Problem("候选正文未确认")
    first = choices[0]
    number = first["案号"]
    if sum(h["案号"]==number for h in hits)!=1: raise Problem("同号多条")
    doc = call("get_judgment",{"caseNo":number,"max_chars":16000})
    if (doc.get("found") is not True or doc.get("caseNo")!=number or doc.get("duplicate_records")!=1
            or len(doc["matches"])!=1 or doc.get("body_available") is not True
            or doc.get("body_truncated") is not False or doc.get("body_unreadable")
            or doc.get("body_markup") or doc.get("ruling_in_body") is not True):
        raise Problem("正文不唯一、缺失或不完整")
    match = doc["matches"][0]
    if identity(match)!=(number,first["法院"],first["日期"]): raise Problem("案号、法院或日期冲突")
    body = match["body"]
    r = doc["body_range"]
    if (r.get("offset")!=0 or r.get("has_more") is not False or r.get("returned_chars")!=len(body)
            or r.get("total_chars")!=len(body) or len(body)>16000):
        raise Problem("正文范围异常")
    return {"模式":"文书查 MCP 单案定位，非穷尽检索","主题":a.live,"候选数":len(hits),
            "已读记录":{k:first[k] for k in ("案号","法院","日期")},**extract(body)}

if __name__=="__main__":
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo",action="store_true")
    mode.add_argument("--live",choices=TOPICS)
    run(p.parse_args())
