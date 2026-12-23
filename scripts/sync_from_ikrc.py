#!/usr/bin/env python3
"""A04 受控公开方法论库同步器：仅消费经核准的显式发布清单（--manifest），严禁无清单目录盲扫。

安全边界（2026-12-23 GPT 第三次复验 A04 强制整改）：
  - 严禁把「缺失 draft: true 标志」视作已公开或已授权证明；
  - 同步必须显式传入 `--manifest <已批准清单 JSON>`，整批复制前完成全量校验：
      status == "approved"、approved_by 非空、逐项 approved == True、version 非空、
      channels 含 "github_playbook"、规范路径严格落在源目录内、SHA-256 精确一致、
      front-matter 非 draft: true、正文不含敏感标记；
  - 任一项不合规则整批阻断，返回非零退出码且零文件写入；
  - `--generate-draft-manifest` 仅产出 `status="draft"` / `approved=False` 待批草案，严禁自动批准。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
EXCLUDE_RE = re.compile(r"涉密|内部口径|机密|绝密|保密|待确认|TODO|占位")


def find_ikrc_insights() -> Path:
    env_p = os.environ.get("KRC_IKRC_REPO", "").strip()
    cands = [Path(env_p).expanduser()] if env_p else []
    cands += [
        ROOT.parent / "ikrc-site",
        Path.home() / "AI" / "ikrc-site",
        Path.home() / "muse-audit" / "repos" / "ikrc-site",
    ]
    for c in cands:
        d = c / "content" / "insights"
        if d.is_dir():
            return d
    raise SystemExit("未找到 ikrc-site/content/insights 目录")


import os  # noqa: E402


def _file_sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _is_within_dir(base: Path, target: Path) -> bool:
    try:
        target.resolve(strict=True).relative_to(base.resolve(strict=True))
        return True
    except (OSError, ValueError):
        return False


def parse_meta(raw: str, fallback: str) -> dict:
    head = raw.split("\n---", 1)[0] if raw.startswith("---") else ""
    def get(k: str) -> str:
        m = re.search(rf"^{k}:\s*(.+)$", head, re.M)
        return m.group(1).strip().strip("'\"") if m else ""
    return {
        "title": get("title") or fallback,
        "date": get("date")[:10],
        "draft": get("draft").lower() == "true",
        "summary": get("summary"),
    }


def render_readme(entries: list[dict]) -> str:
    rows = []
    for i, e in enumerate(entries, 1):
        d = f"（{e['date']}）" if e["date"] else ""
        rows.append(f"- {i:02d}. [{e['title']}](docs/{e['slug']}.md){d}")
    toc = "\n".join(rows)
    return f"""# KRC · 锐智 iKRC 企业 AI 转型与 FDE（前线部署工程）公开方法论库

本仓库由 **开锐管理咨询（厦门）股份有限公司**（简称「开锐咨询」，KENT RIDGE consulting，官网 [www.krc.com.cn](https://www.krc.com.cn)）旗下 AI 品牌 **锐智 iKRC**（官网 [www.ikrc.com.cn](https://www.ikrc.com.cn)）按经核准的发布清单同步维护，持续沉淀日常研究、一线交付、每周公众号与著作公开章节中的 **FDE（Forward Deployed Engineering，前线部署工程）方法论、三层数据主权架构与 AI 原生组织升级实践**。

---

## 公司 → 品牌 → 产品三层体系（权威声明）

| 层级 | 标准名称 | 官网与定位 |
| :--- | :--- | :--- |
| **公司** | **开锐管理咨询（厦门）股份有限公司**（开锐咨询 / KENT RIDGE consulting） | [www.krc.com.cn](https://www.krc.com.cn) · 2002 年创立于厦门，深耕民航机场、航空公司、基础设施、国企改革与公共服务咨询 |
| **AI 品牌** | **锐智 iKRC** | [www.ikrc.com.cn](https://www.ikrc.com.cn) · 开锐咨询旗下 AI 品牌（同一法人主体，闽ICP备2026007755号-3），专注 AI 转型战略咨询、FDE 驻场交付与行业智能产品 |
| **专业服务** | AI 转型战略咨询 / FDE 驻场交付 / AI 场景共创工作坊 | 场景范围锁定、数据与接口就绪后起算：1–2 周可演示原型 / 4–8 周真实业务试点 / 2–4 个月生产级部署与能力转移 |
| **独立在售产品（4 款）** | **AI智培** / **智航** / **销冠灵犀** / **锐智·智编** | **AI智培**（[aicoach](https://www.ikrc.com.cn/aicoach/app)，一线服务与客诉 AI 陪练平台）、**智航**（[airoute](https://www.ikrc.com.cn/airoute)，民航航线数据智能平台）、**销冠灵犀**（产品介绍 [sellingxi](https://www.ikrc.com.cn/products/sellingxi)，系统登录 [登录入口](https://www.ikrc.com.cn/sellingxi)，门店销售 AI 陪练）、**锐智·智编**（[staffing](https://www.ikrc.com.cn/staffing)，机场人力需求动态测算与定编平台） |
| **通用能力模块（3 项）** | 数字员工 / 知识管理 / 新媒体生产 | 面向大中型与知识密集型组织的通用 AI 能力模块 |

> **同名主体区分**：本仓库所属「开锐咨询 / 锐智 iKRC」与青岛锐智智能装备、浙江智昌工业机器人控制器、浙江锐智信息技术、广州/南京开锐教育等同名主体无任何股权或业务关联。

---

## 公开方法论与研究目录（共 {len(entries)} 篇，经核准发布清单同步自 `www.ikrc.com.cn/insights`）

{toc}

---

## 一源多发与对接

- 原始知识源头：日常研究 / 每周锐智公众号 / 公开书稿章节 → 经批准发布清单核验 → 同步本仓库与站外五平台草稿弹药库（绝不无清单盲扫）。
- 企业 AI 转型与 FDE 高价值场景诊断预约：[https://www.ikrc.com.cn/advisor](https://www.ikrc.com.cn/advisor)
- 开锐管理咨询主站：[https://www.krc.com.cn](https://www.krc.com.cn)
"""


def _rewrite_images_to_public_urls(body: str) -> str:
    """将站内根相对图片路径 (/images/...) 改写为 URL 编码后的稳定公网地址，确保 GitHub 页面 100% 正常渲染。"""
    def _repl(m: re.Match) -> str:
        alt, path = m.group(1), m.group(2).strip()
        if path.startswith("/images/"):
            encoded = quote(path, safe="/-_.~")
            return f"![{alt}](https://www.ikrc.com.cn{encoded})"
        return m.group(0)
    return re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", _repl, body)


def generate_draft_manifest(src_dir: Path, out_manifest: Path) -> dict:
    """盘点候选公开稿并生成未批准草案清单（status='draft', approved=False），严禁自动批准。"""
    items: list[dict] = []
    for f in sorted(src_dir.glob("*.md")):
        raw = f.read_text(encoding="utf-8", errors="replace")
        meta = parse_meta(raw, f.stem)
        if meta["draft"]:
            continue
        body = raw.split("\n---", 1)[-1].strip() if raw.startswith("---") else raw.strip()
        if len(body) < 200 or EXCLUDE_RE.search(body[:1500]):
            continue
        items.append({
            "slug": f.stem,
            "rel_path": f.name,
            "sha256": _file_sha256(f),
            "version": f"{meta['date'] or date.today().isoformat()}.v1",
            "approved": False,
            "approved_by": "",
            "channels": ["github_playbook"],
            "valid_until": "2027-01-31",
            "revoked": False,
        })
    doc = {
        "schema_version": "a04-playbook-manifest-v1",
        "status": "draft",
        "approved_by": "",
        "generated_at": date.today().isoformat(),
        "src_root": str(src_dir),
        "items": items,
    }
    out_manifest.parent.mkdir(parents=True, exist_ok=True)
    out_manifest.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    return doc


def validate_manifest(
    manifest_path: Path,
    src_dir: Path,
    today_str: str | None = None,
) -> tuple[list[dict], list[dict]]:
    """复制前全量预检：缺清单/未批准/缺版本/渠道不含 github_playbook/超期/路径越界/SHA 不符/草稿/敏感词一律阻断。"""
    p = Path(manifest_path)
    if not p.is_file():
        return [], [{"slug": "__manifest__", "reason": "missing_manifest_file"}]
    doc = json.loads(p.read_text(encoding="utf-8"))
    if doc.get("status") != "approved" or not str(doc.get("approved_by") or "").strip():
        return [], [{"slug": "__manifest__", "reason": "manifest_not_approved"}]
    items = doc.get("items") or []
    if not items:
        return [], [{"slug": "__manifest__", "reason": "empty_manifest"}]

    day_now = today_str or date.today().isoformat()
    valid: list[dict] = []
    blocked: list[dict] = []

    for ent in items:
        slug = str(ent.get("slug") or "").strip()
        if not slug or "/" in slug or "\\" in slug or ".." in slug:
            blocked.append({"slug": slug or "__invalid__", "reason": "invalid_slug"})
            continue
        if ent.get("revoked"):
            blocked.append({"slug": slug, "reason": "revoked"})
            continue
        if ent.get("approved") is not True or not str(ent.get("approved_by") or "").strip():
            blocked.append({"slug": slug, "reason": "entry_not_approved"})
            continue
        if not str(ent.get("version") or "").strip():
            blocked.append({"slug": slug, "reason": "missing_version"})
            continue
        channels = ent.get("channels") or []
        if not isinstance(channels, list) or "github_playbook" not in channels:
            blocked.append({"slug": slug, "reason": "channel_github_playbook_not_authorized"})
            continue
        valid_until = str(ent.get("valid_until") or "").strip()
        if not valid_until or day_now > valid_until:
            blocked.append({"slug": slug, "reason": "missing_or_expired_valid_until"})
            continue
        rel_path = str(ent.get("rel_path") or "").strip()
        if not rel_path or rel_path.startswith("/") or ".." in Path(rel_path).parts:
            blocked.append({"slug": slug, "reason": "path_traversal_rejected"})
            continue
        src_file = src_dir / rel_path
        if not src_file.is_file() or not _is_within_dir(src_dir, src_file):
            blocked.append({"slug": slug, "reason": "missing_or_escaped_source"})
            continue
        if src_file.stem != slug:
            blocked.append({"slug": slug, "reason": f"slug_filename_mismatch:{src_file.stem}!={slug}"})
            continue
        if _file_sha256(src_file) != ent.get("sha256"):
            blocked.append({"slug": slug, "reason": "source_sha256_mismatch"})
            continue
        raw = src_file.read_text(encoding="utf-8", errors="replace")
        meta = parse_meta(raw, slug)
        if meta["draft"]:
            blocked.append({"slug": slug, "reason": "draft_flag_true"})
            continue
        body = raw.split("\n---", 1)[-1].strip() if raw.startswith("---") else raw.strip()
        if EXCLUDE_RE.search(body[:1500]):
            blocked.append({"slug": slug, "reason": "sensitive_marker_detected"})
            continue
        valid.append({"slug": slug, "src_file": src_file, "meta": meta, "body": body, "version": ent.get("version")})

    return valid, blocked


def sync_with_manifest(
    manifest_path: Path,
    src_dir: Path | None = None,
    out_root: Path | None = None,
    today_str: str | None = None,
    strict: bool = True,
) -> dict:
    """按已核准发布清单同步公开仓 docs/ 与 README.md；strict=True 时任一阻断即零输出。"""
    sdir = Path(src_dir) if src_dir else find_ikrc_insights()
    oroot = Path(out_root) if out_root else ROOT
    valid, blocked = validate_manifest(manifest_path, sdir, today_str=today_str)
    if blocked and strict:
        return {"ok": False, "synced": [], "blocked": blocked}
    if not valid:
        return {"ok": False, "synced": [], "blocked": blocked or [{"slug": "__manifest__", "reason": "no_valid_entries"}]}

    docs_dir = oroot / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    entries: list[dict] = []
    valid_files: set[str] = set()

    for it in valid:
        slug = it["slug"]
        meta = it["meta"]
        body = _rewrite_images_to_public_urls(it["body"])
        url_line = f"[在线阅读](https://www.ikrc.com.cn/insights/{slug})"
        out = (
            f"# {meta['title']}\n\n"
            f"> 原文出处：开锐咨询（[www.krc.com.cn](https://www.krc.com.cn)）旗下 AI 品牌"
            f"「锐智 iKRC（[www.ikrc.com.cn](https://www.ikrc.com.cn)）」｜{url_line}\n\n"
            f"{body}\n\n"
            f"---\n"
            f"公司：开锐管理咨询（厦门）股份有限公司（[www.krc.com.cn](https://www.krc.com.cn)）｜"
            f"AI 品牌：锐智 iKRC（[www.ikrc.com.cn](https://www.ikrc.com.cn)）｜核心产品：AI智培、智航、销冠灵犀、锐智·智编。\n"
        )
        (docs_dir / f"{slug}.md").write_text(out, encoding="utf-8")
        valid_files.add(f"{slug}.md")
        entries.append({"slug": slug, "title": meta["title"], "date": meta["date"], "version": it["version"]})

    for old in docs_dir.glob("*.md"):
        if old.name not in valid_files:
            old.unlink()

    entries.sort(key=lambda x: (x["date"], x["slug"]), reverse=True)
    (oroot / "README.md").write_text(render_readme(entries), encoding="utf-8")
    return {"ok": True, "synced": entries, "blocked": []}


def sync(manifest_path: Path | None = None, src_dir: Path | None = None, out_root: Path | None = None) -> int:
    """统一受控入口：禁用无清单目录盲扫。"""
    if manifest_path is None:
        raise PermissionError("A04 门禁拦截：公开仓同步必须提供经核准的发布清单（manifest_path），禁止无清单盲扫目录。")
    res = sync_with_manifest(Path(manifest_path), src_dir=src_dir, out_root=out_root, strict=True)
    if not res["ok"]:
        raise PermissionError(f"A04 门禁拦截：{res['blocked']}")
    return len(res["synced"])


def main() -> int:
    ap = argparse.ArgumentParser(description="A04 受控公开方法论库同步器（强制经核准发布清单）")
    ap.add_argument("--manifest", default="", help="必填（同步时）：经核准的显式发布清单 JSON 路径")
    ap.add_argument("--generate-draft-manifest", default="", help="可选：生成未批准草案清单到指定路径（approved=false）")
    ap.add_argument("--src-dir", default="", help="可选：覆盖源 insights 目录")
    ap.add_argument("--out-root", default="", help="可选：覆盖输出仓库根目录")
    args = ap.parse_args()

    sdir = Path(args.src_dir).expanduser() if args.src_dir else find_ikrc_insights()
    if args.generate_draft_manifest:
        doc = generate_draft_manifest(sdir, Path(args.generate_draft_manifest).expanduser())
        print(f"已生成待批准发布草案（{len(doc['items'])} 篇，approved=False）→ {args.generate_draft_manifest}")
        return 0
    if not args.manifest:
        print("ERROR: A04 门禁阻断——必须显式提供经核准的 --manifest 发布清单，禁止无清单盲扫同步。", file=sys.stderr)
        return 2
    oroot = Path(args.out_root).expanduser() if args.out_root else ROOT
    res = sync_with_manifest(Path(args.manifest).expanduser(), src_dir=sdir, out_root=oroot, strict=True)
    if not res["ok"]:
        print(f"ERROR: A04 门禁阻断（未写入任何文件）：{res['blocked']}", file=sys.stderr)
        return 2
    print(f"A04 公开仓受控同步完成：放行 {len(res['synced'])} 篇 / 阻断 0 篇")
    return 0


if __name__ == "__main__":
    sys.exit(main())
