#!/usr/bin/env python3
"""Read-only public Wenshucha MCP client. No installation, secrets or local files."""
import json
import re
import sys
import urllib.error
import urllib.request

ENDPOINT = "https://mcp.wenshucha.com/mcp"
# Intentionally public, shared and rate-limited. Never use a personal key here.
PUBLIC_ID = "wsc_demo_case_skill_v1"
SCHEMA = {
    "search_judgments": ({"q"}, {"province", "court", "year_from", "year_to", "pageSize", "match_mode"}),
    "get_judgment": ({"caseNo"}, {"offset", "max_chars"}),
    "verify_case_number": ({"caseNo"}, set()),
    "verify_quote": ({"caseNo", "quote"}, set()),
}
SIZES = {"q": 100, "province": 16, "court": 60, "caseNo": 64, "quote": 360, "match_mode": 8}
BOUNDS = {"pageSize": (1, 10), "offset": (0, 1000000), "max_chars": (100, 16000),
          "year_from": (1900, 2100), "year_to": (1900, 2100)}


class Problem(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise Problem("redirect_blocked")


def validate(tool, args):
    if not isinstance(tool, str) or tool not in SCHEMA or not isinstance(args, dict):
        raise Problem("invalid_tool_or_arguments")
    required, optional = SCHEMA[tool]
    if not required.issubset(args) or set(args) - required - optional:
        raise Problem("missing_or_unexpected_argument")
    args = dict(args)
    if isinstance(args.get("caseNo"), str):
        args["caseNo"] = args["caseNo"].strip().translate(str.maketrans("（）號", "()号"))
    for key, val in args.items():
        if key in BOUNDS:
            low, high = BOUNDS[key]
            if type(val) is not int or not low <= val <= high:
                raise Problem("invalid_number")
        elif not isinstance(val, str) or not val.strip() or len(val) > SIZES[key]:
            raise Problem("invalid_text")
        elif re.search(r"@|https?://|wsc_|(?<!\d)(?:\d[\s.\-()]*){11,}|(?:地址|电话|身份证|收件人|姓名|住所地|手机号)[：:]|[\x00-\x1f]", val, re.I):
            raise Problem("remove_personal_or_sensitive_input")
    if args.get("year_from", 1900) > args.get("year_to", 2100):
        raise Problem("invalid_year_range")
    if "caseNo" in args and not re.fullmatch(r"[（(][0-9]{4}[)）][\u3400-\u9fff0-9A-Za-z\-之 ]+号(?:之[一二三四五六七八九十\d]+)?", args["caseNo"]):
        raise Problem("check_case_number_format")
    if tool == "search_judgments":
        if args.get("match_mode", "auto") not in ("auto", "terms", "phrase"):
            raise Problem("invalid_match_mode")
        args.setdefault("pageSize", 5)
    if tool == "get_judgment":
        args.setdefault("max_chars", 8000)
    if tool == "verify_quote" and len(args["quote"].strip()) < 6:
        raise Problem("quote_too_short")
    return args


def decode(raw, tool):
    envelope = json.loads(raw)
    if not isinstance(envelope, dict) or envelope.get("id") != 1 or envelope.get("jsonrpc") != "2.0" or "error" in envelope:
        raise Problem("rpc_error")
    result = envelope.get("result")
    if not isinstance(result, dict):
        raise Problem("invalid_result")
    chunks = result.get("content")
    if not isinstance(chunks, list) or len(chunks) != 1 or not isinstance(chunks[0], dict):
        raise Problem("invalid_content")
    text = chunks[0].get("text")
    if not isinstance(text, str):
        raise Problem("invalid_text_response")
    if result.get("isError"):
        if re.search(r"额度|限取|每天限|上限|频率|限流|quota|rate limit", text, re.I):
            raise Problem("limit_reached")
        raise Problem("tool_error")
    obj = json.loads(text)
    if not isinstance(obj, dict) or "error" in obj:
        raise Problem("invalid_data")
    if tool == "search_judgments":
        if not isinstance(obj.get("results"), list) or type(obj.get("total")) is not int:
            raise Problem("search_unavailable")
    elif tool == "get_judgment":
        if type(obj.get("found")) is not bool:
            raise Problem("unconfirmed_case")
        obj.pop("struct", None)
    elif obj.get("verdict") not in (("exists", "not_found") if tool == "verify_case_number"
                                    else ("verified", "not_in_this_case", "not_found")):
        raise Problem("unconfirmed_verdict")
    if tool == "search_judgments":
        fields = {"caseNo", "court", "date", "province", "year", "cause", "has_body",
                  "body_chars", "body_truncated", "body_unreadable", "body_markup", "excerpt"}
        obj["results"] = [{k: v for k, v in hit.items() if k in fields} for hit in obj["results"]]
    obj.pop("title", None)
    for key in ("matches", "found_in"):
        for hit in obj.get(key) or []:
            hit.pop("title", None)
    # Keep service data separate from UI instructions and never echo service messages.
    return {k: v for k, v in obj.items() if k not in ("_coverage", "_quota")}


def call(tool, args):
    args = validate(tool, args)
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": tool, "arguments": args}}
    req = urllib.request.Request(ENDPOINT, json.dumps(payload).encode(), headers={
        "Content-Type": "application/json", "Accept": "application/json, text/event-stream",
        "User-Agent": "Wenshucha-Case-Skill/1.0.1", "x-api-key": PUBLIC_ID})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=25) as response:
        raw = response.read(2000001)
        if len(raw) > 2000000:
            raise Problem("response_too_large")
    obj = decode(raw, tool)
    if tool == "verify_quote" and obj.get("verdict") == "verified":
        if obj.get("quote") != args["quote"] or obj.get("scoped_to_case") != args["caseNo"]:
            raise Problem("scope_or_quote_mismatch")
        if not any(x.get("caseNo") == args["caseNo"] for x in obj.get("found_in", [])):
            raise Problem("wrong_case")
    if tool == "get_judgment" and obj.get("found"):
        if not obj.get("matches") or obj["matches"][0].get("caseNo") != args["caseNo"]:
            raise Problem("wrong_case")
    if tool == "verify_case_number" and obj.get("verdict") == "exists" and obj.get("caseNo") != args["caseNo"]:
        raise Problem("wrong_case")
    return obj


def demo(progress=None):
    if progress is None:
        progress = {}
    # A reproducible public example, without any personal input.
    case = "(2024)浙0328民初3379号"
    quote = "双方已对尚欠的货款金额及还款时间做了明确的结算和约定，本院予以确认。"
    hits = call("search_judgments", {"q": "眼镜配件 货款 欠条", "court": "文成县人民法院", "pageSize": 5})
    if not any(x.get("caseNo") == case and x.get("has_body") for x in hits["results"]):
        raise Problem("sample_not_in_search")
    progress["search_hit"] = case
    checked = call("verify_case_number", {"caseNo": case})
    if checked.get("verdict") != "exists" or checked.get("caseNo") != case:
        raise Problem("sample_not_verified")
    progress["case_check"] = {k: checked.get(k) for k in ("caseNo", "court", "date")}
    doc = call("get_judgment", {"caseNo": case})
    match = (doc.get("matches") or [{}])[0]
    body = match.get("body") or ""
    if (not doc.get("found") or not doc.get("body_available") or doc.get("body_truncated")
            or doc.get("body_unreadable") or doc.get("body_markup") or not doc.get("ruling_in_body")
            or doc.get("body_range", {}).get("has_more") or doc.get("duplicate_records") != 1
            or any(not match.get(k) or match[k] != checked.get(k) for k in ("caseNo", "court", "date"))
            or quote not in body or "判决如下" not in body
            or "。" not in body.split("判决如下", 1)[1][:180]):
        raise Problem("sample_needs_manual_review")
    progress["body_checked"] = True
    citation = call("verify_quote", {"caseNo": case, "quote": quote})
    if (citation.get("verdict") != "verified" or citation.get("scoped_to_case") != case
            or citation.get("quote") != quote or not any(
                all(item.get(k) == checked.get(k) for k in ("caseNo", "court", "date"))
                for item in citation.get("found_in", []))):
        raise Problem("quote_unconfirmed")
    return {"demo": True, "caseNo": case, "court": match["court"], "date": match["date"],
            "quote": quote, "quote_check": "same_case_and_literal",
            "ruling_excerpt": body.split("判决如下", 1)[1].lstrip("：:\n ").split("。", 1)[0] + "。",
            "source": "文书查 MCP（库内文本，供人工复核）"}


def main():
    progress = {}
    try:
        if sys.argv[1:] == ["--demo"]:
            obj = demo(progress)
        elif not sys.argv[1:]:
            data = json.loads(sys.stdin.buffer.read(8193).decode("utf-8"))
            if not isinstance(data, dict) or set(data) != {"tool", "arguments"}:
                raise Problem("invalid_request")
            obj = call(data["tool"], data["arguments"])
        else:
            raise Problem("use_stdin_json_or_demo")
        print(json.dumps(obj, ensure_ascii=False))
        return 0
    except urllib.error.HTTPError as exc:
        reason = "http_" + str(exc.code)
    except (OSError, urllib.error.URLError):
        reason = "network_or_timeout"
    except Problem as exc:
        reason = str(exc)
    except (ValueError, KeyError, AttributeError, TypeError, IndexError):
        reason = "invalid_json_or_schema"
    print(json.dumps({"status": "partial" if progress else "not_verified", "reason": reason, "completed": progress}))
    return 1


if __name__ == "__main__":
    sys.exit(main())
