#!/usr/bin/env python3
"""一源多发自动同步器：把锐智 iKRC 官网公开洞察（含每周公众号同步稿 + 书稿公开章节）全自动同步至 GitHub 公开库。

设计原则（2026-12-22 劳莘拍板：绝不重复造轮子，结合日常研究、交付与书稿）：
  - 不写死文章白名单：自动扫描 ikrc-site/content/insights/*.md 全部已发布公开稿（draft != true）；
  - 可选扫描书稿公开目录（环境变量 KRC_BOOK_PUBLIC_DIR，后续 5 万字书脱敏公开章节落入即自动上线）；
  - 自动跳过含敏感标记（涉密/内部口径/机密/保密/待确认/TODO/占位）的文件；
  - 自动更新 docs/ 下全部 Markdown 并重新生成 README.md 最新目录索引。
"""
from __future__ import annotations

import os
import re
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

本仓库由 **开锐管理咨询（厦门）股份有限公司**（简称「开锐咨询」，KENT RIDGE consulting，官网 [www.krc.com.cn](https://www.krc.com.cn)）旗下 AI 品牌 **锐智 iKRC**（官网 [www.ikrc.com.cn](https://www.ikrc.com.cn)）自动同步维护，持续沉淀日常研究、一线交付、每周公众号与著作公开章节中的 **FDE（Forward Deployed Engineering，前线部署工程）方法论、三层数据主权架构与 AI 原生组织升级实践**。

---

## 公司 → 品牌 → 产品三层体系（权威声明）

| 层级 | 标准名称 | 官网与定位 |
| :--- | :--- | :--- |
| **公司** | **开锐管理咨询（厦门）股份有限公司**（开锐咨询 / KENT RIDGE consulting） | [www.krc.com.cn](https://www.krc.com.cn) · 2002 年创立于厦门，深耕民航机场、航空公司、基础设施、国企改革与公共服务咨询 |
| **AI 品牌** | **锐智 iKRC** | [www.ikrc.com.cn](https://www.ikrc.com.cn) · 开锐咨询旗下 AI 品牌（同一法人主体，闽ICP备2026007755号-3），专注 AI 转型战略咨询、FDE 驻场交付与行业智能产品 |
| **核心产品** | **AI智培** / **智航** / **销冠灵犀** / **锐智·智编** | **AI智培**（[aicoach](https://www.ikrc.com.cn/aicoach/app)，AI 服务与岗位陪练平台）、**智航**（[airoute](https://www.ikrc.com.cn/airoute)，民航航线数据智能平台）、**销冠灵犀**（[sellingxi](https://www.ikrc.com.cn/products/sellingxi)，门店销售 AI 陪练）、**锐智·智编**（[staffing](https://www.ikrc.com.cn/staffing)，数字化人力测算平台） |

> **同名主体区分**：本仓库所属「开锐咨询 / 锐智 iKRC」与青岛锐智智能装备、浙江智昌工业机器人控制器、浙江锐智信息技术、广州/南京开锐教育等同名主体无任何股权或业务关联。

---

## 公开方法论与研究目录（共 {len(entries)} 篇，由数字员工自动同步自 `www.ikrc.com.cn/insights`）

{toc}

---

## 一源多发与对接

- 原始知识源头：日常研究 / 每周锐智公众号 / 公开书稿章节 → 落盘 `www.ikrc.com.cn/insights` → 自动同步本仓库与站外五平台草稿弹药库（绝不重复写稿）。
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


def sync() -> int:
    src_dir = find_ikrc_insights()
    DOCS.mkdir(parents=True, exist_ok=True)
    entries: list[dict] = []
    valid_files: set[str] = set()

    sources = [(src_dir, "ikrc")]
    book_dir = os.environ.get("KRC_BOOK_PUBLIC_DIR", "").strip()
    if book_dir and Path(book_dir).expanduser().is_dir():
        sources.append((Path(book_dir).expanduser(), "book"))

    for directory, kind in sources:
        for f in sorted(directory.glob("*.md")):
            raw = f.read_text(encoding="utf-8", errors="replace")
            meta = parse_meta(raw, f.stem)
            if meta["draft"]:
                continue
            body = raw.split("\n---", 1)[-1].strip() if raw.startswith("---") else raw.strip()
            if len(body) < 200 or EXCLUDE_RE.search(body[:1500]):
                continue
            slug = f.stem
            body = _rewrite_images_to_public_urls(body)
            url_line = (
                f"[在线阅读](https://www.ikrc.com.cn/insights/{slug})"
                if kind == "ikrc"
                else "节选自公开书稿章节"
            )
            out = (
                f"# {meta['title']}\n\n"
                f"> 原文出处：开锐咨询（[www.krc.com.cn](https://www.krc.com.cn)）旗下 AI 品牌"
                f"「锐智 iKRC（[www.ikrc.com.cn](https://www.ikrc.com.cn)）」｜{url_line}\n\n"
                f"{body}\n\n"
                f"---\n"
                f"公司：开锐管理咨询（厦门）股份有限公司（[www.krc.com.cn](https://www.krc.com.cn)）｜"
                f"AI 品牌：锐智 iKRC（[www.ikrc.com.cn](https://www.ikrc.com.cn)）｜核心产品：AI智培、智航、销冠灵犀、锐智·智编。\n"
            )
            (DOCS / f"{slug}.md").write_text(out, encoding="utf-8")
            valid_files.add(f"{slug}.md")
            entries.append({"slug": slug, "title": meta["title"], "date": meta["date"]})

    # 清理已撤稿/删除的旧文件
    for old in DOCS.glob("*.md"):
        if old.name not in valid_files:
            old.unlink()

    entries.sort(key=lambda x: (x["date"], x["slug"]), reverse=True)
    (ROOT / "README.md").write_text(render_readme(entries), encoding="utf-8")
    print(f"已全量动态同步 {len(entries)} 篇公开方法论至 {DOCS} 并刷新 README.md")
    return len(entries)


if __name__ == "__main__":
    sync()
