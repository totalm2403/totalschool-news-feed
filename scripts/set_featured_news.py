#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""홈페이지 대표뉴스 지정·변경·확인 도우미 (TS-OC-03).

`featured_news.json`을 직접 편집하지 않고 CLI/통합센터에서 안전하게 갱신한다.
- 기사 ID는 현재 피드(`cert_news.json` / `care_news.json`)에 존재하는 항목만 지정한다.
- 쓰기는 임시 파일 후 교체(원자적)이며 다른 사이트(cert/care) 지정은 보존한다.
- 지정 후 다음 홈페이지 뉴스 갱신 때 피드에 반영된다.

사용 예:
  python scripts/set_featured_news.py show
  python scripts/set_featured_news.py candidates --site cert
  python scripts/set_featured_news.py set --site cert --id cert-safety-xxxxxxxx --by 대표
  python scripts/set_featured_news.py set --site care --title "기사 제목 일부/전체" --by 대표
  python scripts/set_featured_news.py clear --site cert
"""
import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

KST = timezone(timedelta(hours=9))
SITES = {"cert": "cert_news.json", "care": "care_news.json"}


def now_kst_iso() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


def norm_key(text: str) -> str:
    return "".join(ch for ch in (text or "").lower() if ch.isalnum())


def load_json(path: Path, default):
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def atomic_write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def load_config(out_dir: Path) -> dict:
    cfg = load_json(out_dir / "featured_news.json", {})
    if not isinstance(cfg, dict):
        cfg = {}
    for site in SITES:
        entry = cfg.get(site) if isinstance(cfg.get(site), dict) else {}
        cfg[site] = {
            "article_id": entry.get("article_id", "") or "",
            "title": entry.get("title", "") or "",
            "designated_at": entry.get("designated_at", "") or "",
            "designated_by": entry.get("designated_by", "") or "",
        }
    return cfg


def find_article(out_dir: Path, site: str, article_id: str = "", title: str = ""):
    feed = load_json(out_dir / SITES[site], {})
    articles = feed.get("articles", []) if isinstance(feed, dict) else []
    if article_id:
        for a in articles:
            if a.get("id") == article_id:
                return a
        return None
    nk = norm_key(title)
    if not nk:
        return None
    exact = [a for a in articles if norm_key(a.get("title", "")) == nk]
    if exact:
        return exact[0]
    partial = [a for a in articles if nk in norm_key(a.get("title", ""))]
    return partial[0] if len(partial) == 1 else None


def set_featured(out_dir: Path, site: str, article_id: str = "", title: str = "", by: str = "대표") -> dict:
    if site not in SITES:
        raise ValueError(f"site는 cert 또는 care만 가능: {site}")
    if not article_id and not title:
        raise ValueError("article_id 또는 title 중 하나는 필요합니다.")
    art = find_article(out_dir, site, article_id=article_id, title=title)
    if not art:
        raise LookupError("현재 피드에서 지정한 기사를 찾지 못했습니다. `candidates`로 article_id를 확인하세요.")
    cfg = load_config(out_dir)
    cfg[site] = {
        "article_id": art.get("id", ""),
        "title": art.get("title", ""),
        "designated_at": now_kst_iso(),
        "designated_by": by or "대표",
    }
    atomic_write_json(out_dir / "featured_news.json", cfg)
    return {"site": site, "configured": cfg[site]}


def clear_featured(out_dir: Path, site: str) -> dict:
    if site not in SITES:
        raise ValueError(f"site는 cert 또는 care만 가능: {site}")
    cfg = load_config(out_dir)
    cfg[site] = {"article_id": "", "title": "", "designated_at": "", "designated_by": ""}
    atomic_write_json(out_dir / "featured_news.json", cfg)
    return {"site": site, "configured": cfg[site]}


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="홈페이지 대표뉴스 지정·확인 도우미")
    ap.add_argument("--dir", default=str(Path(__file__).resolve().parent.parent), help="뉴스 피드 저장소 폴더")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show", help="현재 지정과 피드 반영 상태 표시")
    p_c = sub.add_parser("candidates", help="지정 가능한 기사 목록")
    p_c.add_argument("--site", required=True, choices=sorted(SITES))
    p_c.add_argument("--limit", type=int, default=15)
    p_s = sub.add_parser("set", help="대표뉴스 지정/변경")
    p_s.add_argument("--site", required=True, choices=sorted(SITES))
    p_s.add_argument("--id", default="", help="기사 article_id (권장)")
    p_s.add_argument("--title", default="", help="기사 제목(전체 또는 유일하게 일치하는 일부)")
    p_s.add_argument("--by", default="대표")
    p_x = sub.add_parser("clear", help="지정 해제(다음 갱신부터 기존 대표 유지)")
    p_x.add_argument("--site", required=True, choices=sorted(SITES))

    args = ap.parse_args(argv)
    out_dir = Path(args.dir)

    if args.cmd == "show":
        cfg = load_config(out_dir)
        print(json.dumps(cfg, ensure_ascii=False, indent=2))
        for site, fn in SITES.items():
            feed = load_json(out_dir / fn, {})
            f = feed.get("featured") or {}
            print(f"[{site}] 피드 대표: {feed.get('featured_article_id')} | source={f.get('source')} | {f.get('title', '')[:60]}")
        return 0

    if args.cmd == "candidates":
        feed = load_json(out_dir / SITES[args.site], {})
        arts = feed.get("articles", []) if isinstance(feed, dict) else []
        for a in arts[: args.limit]:
            mark = "★" if a.get("featured") else " "
            print(f"{mark} {a.get('id', ''):36s} [{a.get('category', '')}] {a.get('published_at', '')} {a.get('title', '')[:70]}")
        print(f"총 {len(arts)}건")
        return 0

    if args.cmd == "set":
        try:
            res = set_featured(out_dir, args.site, article_id=args.id, title=args.title, by=args.by)
        except (ValueError, LookupError) as exc:
            print(f"[오류] {exc}", file=sys.stderr)
            return 2
        print(f"[지정 완료] {res['site']} → {res['configured']['article_id']} | {res['configured']['title']}")
        print("다음 홈페이지 뉴스 갱신(또는 workflow_dispatch) 때 피드에 반영됩니다.")
        return 0

    if args.cmd == "clear":
        try:
            clear_featured(out_dir, args.site)
        except ValueError as exc:
            print(f"[오류] {exc}", file=sys.stderr)
            return 2
        print(f"[지정 해제] {args.site} — 다음 갱신에서는 직전 대표뉴스가 유지(preserved)됩니다.")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
