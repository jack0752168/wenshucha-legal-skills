#!/usr/bin/env python3
"""Offline audit. Only counts, predefined column names and record indices leave this script."""
import argparse
import csv
import datetime
import html
import io
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

COLUMNS = {"案号": ("案号","案件编号","caseNo"), "法院": ("法院名称","法院","court"),
           "日期": ("裁判日期","裁判时间","date"), "类型": ("文书类型","docType"),
           "案由": ("案由","cause"), "正文": ("正文","文书全文","全文","body"),
           "理由": ("本院认为","法院认为","裁判理由","reasoning"),
           "结果": ("裁判结果","判决主文","判决结果","ruling")}
DEMO = """案号,法院名称,裁判日期,文书类型,案由,正文,本院认为,裁判结果
模拟甲,甲院,2024-01-02,判决书,示例甲,本院认为已交货。判决如下：支付货款。,本院认为已交货。,支付货款。
模拟乙,乙院,2024-02-31,裁定书,示例乙,裁定如下：准许撤诉。,,准许撤诉。
模拟甲,甲院,2024-01-02,判决书,示例甲,判决如下：驳回请求。,证据不足。,驳回请求。
模拟丙,丙院,2024-03-03,判决书,示例甲,,,
"""

def clean(v):
    val = unicodedata.normalize("NFKC", html.unescape(v))
    val = re.sub(r"<[^<>]{1,500}>", "", val)
    val = re.sub(r"[\s\u200b\ufeff\u3000]+", "", val)
    return "" if val.lower() in ("null","none","-","nan","n/a","暂无","无数据") else val

def audit(f):
    csv.field_size_limit(4_000_000)
    rows = csv.reader(f, strict=True)
    header = [clean(c) for c in next(rows, [])]
    if not header or len(set(header)) != len(header) or "" in header:
        raise ValueError("表头为空或重复")
    keys = {k:[header.index(a) for a in aliases if a in header] for k,aliases in COLUMNS.items()}
    if not keys["案号"] or sum(bool(v) for v in keys.values()) < 2:
        raise ValueError("需要案号和至少一个其他已知列")
    counts = Counter()
    issues, samples = Counter(), defaultdict(list)
    by_type, seen, causes = defaultdict(Counter), defaultdict(list), Counter()
    n = 0
    def issue(k):
        issues[k] += 1
        if len(samples[k]) < 12:
            samples[k].append(n)
    for row in rows:
        if not row: continue
        n += 1
        if n > 10000 or len(row) != len(header):
            raise ValueError("超过一万条或列数不符")
        item = {}
        for k, idx in keys.items():
            values = list(dict.fromkeys(v for v in (clean(row[i]) for i in idx) if v))
            if len(values)>1: issue(k+"多列不一致")
            item[k] = values[0] if values else ""
            if values: counts[k]+=1
            elif idx: issue(k+"空值")
        if item["案号"]: seen[item["案号"]].append(n)
        if item["日期"]:
            try:
                date = re.split(r"[T ]",row[keys["日期"][0]].strip())[0]
                if not date: date = item["日期"]
                datetime.datetime.strptime(re.sub("[年/月.]","-",date).rstrip("日"),"%Y-%m-%d")
            except ValueError: issue("日期格式或取值待核")
        if item["案由"]: causes[item["案由"]] += 1
        kind = next((s for s in ("判决","裁定","调解") if s in item["类型"]), "其他或未知")
        group = by_type[kind]
        group["条数"]+=1
        if item["正文"]: group["有正文"]+=1
        if item["理由"] and item["结果"]:
            group["两项有值"]+=1
            if item["正文"] and all(item[k] in item["正文"] for k in ("理由","结果")):
                group["两项均定位"]+=1
        for k in ("理由","结果"):
            if item["正文"] and item[k] and item[k] not in item["正文"]: issue(k+"在正文未定位")
    if not n: raise ValueError("没有数据行")
    dup = [v for v in seen.values() if len(v)>1]
    return {"样本条数":n, "未映射列":[k for k,v in keys.items() if not v],
            "有值条数":{k:counts[k] for k in keys if keys[k]},
            "文书分组":{k:{col:g[col] for col in ("条数","有正文","两项有值","两项均定位")} for k,g in by_type.items()},
            "最大单一案由条数":max(causes.values(),default=0) if causes else None,
            "重复案号组数":len(dup),"同号记录序号示例":[v[:12] for v in dup[:12]],
            "待复核次数":dict(issues),"记录序号示例_不含表头和空行":dict(samples)}

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--demo",action="store_true")
    g.add_argument("--csv",type=Path)
    a = p.parse_args()
    try:
        if a.csv and (a.csv.suffix.lower()!=".csv" or a.csv.is_symlink() or not a.csv.is_file()
                      or a.csv.stat().st_size>64*1024*1024):
            raise ValueError()
        with (io.StringIO(DEMO) if a.demo else a.csv.open("r",encoding="utf-8-sig",newline="")) as f:
            print(json.dumps({"模式":"合成演示" if a.demo else "本地抽样","报告":audit(f)},ensure_ascii=False,indent=2))
    except (OSError, UnicodeError, ValueError, csv.Error):
        sys.exit("未生成报告。请检查 UTF-8 CSV、唯一表头、案号及其他字段、列数、文件大小和行数。")
