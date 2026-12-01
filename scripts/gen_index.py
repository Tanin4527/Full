#!/usr/bin/env python3
"""Generate Full/INDEX.md for the mirrored layout:
  blackmatrix7/<Loon|Clash>/<group>/<Category>/<files>
  metacubex/geosite/<group>/<files>, metacubex/geoip/<files>
  v2fly/<group>/<files>
Run after a Full/ refresh (scripts/update_full.py calls it).
"""
from pathlib import Path

FULL = Path(__file__).resolve().parent.parent


def files_under(d: Path) -> int:
    return sum(1 for f in d.rglob("*") if f.is_file())


def main() -> None:
    out = ["# Full/ 全量镜像索引", "",
           "上游规则的完整镜像，按来源、平台与主题分组。来源鸣谢与使用声明见仓库根目录 README。", ""]
    grand = 0

    base = FULL / "blackmatrix7"
    if base.is_dir():
        total = files_under(base)
        grand += total
        out += ["## blackmatrix7/ios_rule_script",
                "上游：https://github.com/blackmatrix7/ios_rule_script", ""]
        for platform in ("Loon", "Clash"):
            pdir = base / platform
            if not pdir.is_dir():
                continue
            out.append(f"### {platform}")
            out.append("")
            for group in sorted(pdir.iterdir()):
                if not group.is_dir():
                    continue
                cats = sorted(d.name for d in group.iterdir() if d.is_dir())
                out.append(f"- **{group.name}**（{len(cats)} 个分类）：")
                out.append("  " + "、".join(f"`{c}`" for c in cats))
            out.append("")
        out.append(f"**blackmatrix7 合计：{total} 个文件**")
        out.append("")

    base = FULL / "metacubex"
    if base.is_dir():
        total = files_under(base)
        grand += total
        out += ["## MetaCubeX/meta-rules-dat",
                "上游：https://github.com/MetaCubeX/meta-rules-dat", ""]
        gdir = base / "geosite"
        if gdir.is_dir():
            for group in sorted(gdir.iterdir()):
                if not group.is_dir():
                    continue
                names = sorted({f.name.rsplit(".", 1)[0] for f in group.iterdir() if f.is_file()})
                out.append(f"- **geosite/{group.name}**（{len(names)} 个分类）：")
                out.append("  " + "、".join(f"`{n}`" for n in names))
        idir = base / "geoip"
        if idir.is_dir():
            names = sorted({f.name.rsplit(".", 1)[0] for f in idir.iterdir() if f.is_file()})
            out.append(f"- **geoip**（{len(names)} 个分类，国家代码为主）：")
            out.append("  " + "、".join(f"`{n}`" for n in names))
        out.append("")
        out.append(f"**MetaCubeX 合计：{total} 个文件**")
        out.append("")

    base = FULL / "v2fly"
    if base.is_dir():
        total = files_under(base)
        grand += total
        out += ["## v2fly/domain-list-community",
                "上游：https://github.com/v2fly/domain-list-community", ""]
        for group in sorted(base.iterdir()):
            if not group.is_dir():
                continue
            names = sorted(f.name for f in group.iterdir() if f.is_file())
            out.append(f"- **{group.name}**（{len(names)} 个清单）：")
            out.append("  " + "、".join(f"`{n}`" for n in names))
        out.append("")
        out.append(f"**v2fly 合计：{total} 个文件**")
        out.append("")

    out += ["## 整表镜像", "",
            "- `aapls/Ai.list` / `aapls/Ai.yaml` — rules.aapls.com 的 Ai 整表",
            "- `OverseasAI/OverseasAI.list` / `OverseasAI/OverseasAI.yaml` — viewer12/OverseasAI.list 整表",
            "",
            f"**Full/ 文件总计：{grand} + 整表 4 个**", ""]
    (FULL / "INDEX.md").write_text("\n".join(out), encoding="utf-8")
    print(f"INDEX.md 已生成，Full/ 文件总计 {grand} + 4")


if __name__ == "__main__":
    main()
