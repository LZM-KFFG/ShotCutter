# -*- coding: utf-8 -*-
"""素材范围隔离自测：假池子 + 假项目，不起服务、不碰真实数据。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pipeline as pipe

CASHEW = r"D:\素材\腰果\素材"
PERSIM = r"D:\素材\柿饼\素材"


def item(i, folder, name):
    p = folder + "\\" + name
    return {"id": i, "path": p, "name": name, "dur": 6.0, "start": 0.0,
            "index": 0, "tags": ["展示细节"], "tagged": True, "fp": ""}


ITEMS = [
    item("a1", CASHEW, "c1.mp4"), item("a2", CASHEW, "c2.mp4"),
    item("a3", CASHEW, "c3.mp4"),
    item("b1", PERSIM, "p1.mp4"), item("b2", PERSIM, "p2.mp4"),
]
pipe.pool_list = lambda only_tagged=False: [dict(x) for x in ITEMS]

CFG = pipe.load_cfg()


def mk_script(folders=None, with_plan=False):
    s = {"title": "腰果｜原声直剪",
         "tts": {"sentences": [
             {"text": "腰果又大又香", "start": 0.0, "end": 3.0, "hint": "展示细节"},
             {"text": "买两袋更划算", "start": 3.0, "end": 6.0, "hint": "展示细节"},
         ], "total": 6.0}}
    if folders:
        s["folders"] = list(folders)
    if with_plan:
        s["plan"] = {"clips": [{"path": PERSIM + "\\p1.mp4", "want": 2.0,
                                "item_id": "b1", "sentence": 0, "text": ""}]}
    return s


def dirs_of(plan):
    return sorted({str(Path(c["path"]).parent) for c in plan["clips"]})


ok = True
def check(name, cond, extra=""):
    global ok
    print(("  ✅ " if cond else "  ❌ ") + name + (("  " + extra) if extra and not cond else ""))
    ok = ok and bool(cond)


print("1) 脚本自带范围 → 只在腰果里挑")
p = {"id": "t", "folders": [PERSIM]}          # 项目范围故意设成柿饼，验证脚本范围优先
s = mk_script([CASHEW])
plan = pipe.align(p, s, CFG)
check("全在腰果目录", dirs_of(plan) == [CASHEW], str(dirs_of(plan)))
check("范围已固化到脚本", s.get("folders") == [CASHEW], str(s.get("folders")))

print("2) 换镜头不跑出范围")
for i in range(len(plan["clips"])):
    cur = pipe.swap_clip(p, s, i, CFG)
    check("镜头 %d 换后仍在腰果" % i, str(Path(cur["path"]).parent) == CASHEW, cur["path"])

print("3) 脚本没范围 → 用项目范围")
s2 = mk_script()
p2 = {"id": "t2", "folders": [CASHEW]}
plan2 = pipe.align(p2, s2, CFG)
check("全在腰果目录", dirs_of(plan2) == [CASHEW], str(dirs_of(plan2)))

print("4) 范围全无、名字也认不出商品 → 直接报错，不拿整池")
s4 = mk_script()
s4["title"] = "成片"
try:
    pipe.align({"id": "t3"}, s4, CFG)
    check("应当报错", False)
except RuntimeError as exc:
    check("报了明确的错", "素材来源" in str(exc), str(exc))

print("4b) 老脚本标题里带品名 → 按品名锁范围并标记 guessed")
s4b = mk_script()          # title = 腰果｜原声直剪
plan4b = pipe.align({"id": "t5"}, s4b, CFG)
check("锁到腰果", dirs_of(plan4b) == [CASHEW], str(dirs_of(plan4b)))
check("标记为猜的", plan4b["stats"]["guessed"] is True)

print("5) 老脚本没范围但已有镜头 → 换镜头只在同目录（柿饼那 2 条里换）")
s3 = mk_script(with_plan=True)
swapped = pipe.swap_clip({"id": "t4"}, s3, 0, CFG)
check("换到了同目录的另一条", str(Path(swapped["path"]).parent) == PERSIM,
      swapped["path"])
check("没有换成腰果", swapped["item_id"] in ("b1", "b2"), swapped["item_id"])

print("6) 给了范围但目录无效 → 不退回全池")
check("scope_items 返回空", pipe.scope_items(ITEMS, [r"D:\不存在的目录\素材"]) == [])

print("7) 没有范围的手动调用仍可用（素材池整体浏览）")
check("空范围返回全部", len(pipe.scope_items(ITEMS, [])) == 5)

print("8) 同一脚本出多版 → 镜头不能是同一批（批量出片的核心回归）")
MANY = [item("c%02d" % i, CASHEW, "c%02d.mp4" % i) for i in range(12)]
pipe.pool_list = lambda only_tagged=False: [dict(x) for x in MANY]
shared: dict = {}
seen = []
for v in range(3):
    s = mk_script([CASHEW])
    plan = pipe.align({"id": "t6", "folders": [CASHEW]}, s, CFG,
                      seed=None if v == 0 else 2 * 100 + v, used=shared)
    seen.append({c["item_id"] for c in plan["clips"]})
check("三版不是同一批镜头", len({frozenset(x) for x in seen}) == 3,
      str([len(x) for x in seen]))
check("第 2 版和已用镜头基本错开", len(seen[0] & seen[1]) <= 1,
      "重合 %d" % len(seen[0] & seen[1]))


print("9) 素材文件夹填成子目录（切割器导出的「镜头切片」）→ 按上级目录兜底")
hit, used, up = pipe.resolve_scope(ITEMS, [CASHEW + "\\镜头切片"])
check("只取到腰果那批（3 条）", len(hit) == 3, "hit=%d" % len(hit))
check("标记了上溯", up is True)
check("范围已修正为上级目录", used == [CASHEW], str(used))
empty, _used2, up2 = pipe.resolve_scope(ITEMS, [r"D:\不存在的目录\素材"])
check("上级目录也没有就返回空", empty == [] and up2 is False)

print("10) hint 是长词、tag 是短词 → 必须认得出（「展示细节」vs「展示」）")
TWO = [
    {"id": "s1", "path": CASHEW + "\\s1.mp4", "name": "s1.mp4", "dur": 6.0,
     "start": 0.0, "index": 0, "tags": ["展示", "厨房"], "tagged": True},
    {"id": "s2", "path": CASHEW + "\\s2.mp4", "name": "s2.mp4", "dur": 6.0,
     "start": 0.0, "index": 1, "tags": ["户外", "人物"], "tagged": True},
]
pipe.pool_list = lambda only_tagged=False: [dict(x) for x in TWO]
w, b = pipe._tag_pack(("展示", "厨房"))
check("长词命中短 tag", pipe._rel("展示细节", w, b) == 1.0)
check("不沾的词不乱认", pipe._rel("户外", w, b) == 0.0)
s10 = mk_script([CASHEW])          # 两句 hint 都是「展示细节」
plan10 = pipe.align({"id": "t7", "folders": [CASHEW]}, s10, CFG)
check("首镜挑到「展示」那条", plan10["clips"][0]["item_id"] == "s1",
      plan10["clips"][0]["item_id"])

print("11) 换一个不重复：候选轮完一圈才回到最优")
THREE = [item("d%d" % i, CASHEW, "d%d.mp4" % i) for i in range(3)]
pipe.pool_list = lambda only_tagged=False: [dict(x) for x in THREE]
s11 = mk_script([CASHEW])
pipe.align({"id": "t8", "folders": [CASHEW]}, s11, CFG)
got = [s11["plan"]["clips"][0]["item_id"]]
for _ in range(2):
    got.append(pipe.swap_clip({"id": "t8"}, s11, 0, CFG)["item_id"])
check("连换三次拿到三条不同素材", len(set(got)) == 3, str(got))
last = pipe.swap_clip({"id": "t8"}, s11, 0, CFG)
check("轮完一圈有提示", bool(last.get("note")), str(last.get("note")))
check("换过自动上锁", last.get("lock") is True)

print("12) 锁住的镜头，「自动对齐」不覆盖")
MANY12 = [item("e%02d" % i, CASHEW, "e%02d.mp4" % i) for i in range(12)]
pipe.pool_list = lambda only_tagged=False: [dict(x) for x in MANY12]
s12 = mk_script([CASHEW])
pipe.align({"id": "t9", "folders": [CASHEW]}, s12, CFG)
pipe.lock_clip({"id": "t9"}, s12, 0, True)
fixed = s12["plan"]["clips"][0]
fixed_id, fixed_ss = fixed["item_id"], fixed["ss"]
plan12 = pipe.align({"id": "t9", "folders": [CASHEW]}, s12, CFG, seed=99)
kept = s12["plan"]["clips"][0]
check("锁定的一镜素材没变", kept["item_id"] == fixed_id, kept["item_id"])
check("取用起点也没变", abs(kept["ss"] - fixed_ss) < 0.01, "%s vs %s" % (kept["ss"], fixed_ss))
check("标记为锁定", kept.get("lock") is True)
check("stats 记录锁定数", plan12["stats"]["locked"] == 1, str(plan12["stats"].get("locked")))
pipe.lock_clip({"id": "t9"}, s12, 0, False)
check("解锁后标记清掉", s12["plan"]["clips"][0].get("lock") is False)


print("13) 素材池偏短 → 镜头跟着收紧，不靠慢放/定格硬凑")
def short(i, dur, tags=("展示细节", "厨房")):
    return {"id": "f%d" % i, "path": CASHEW + "\\f%d.mp4" % i, "name": "f%d.mp4" % i,
            "dur": dur, "start": 0.0, "index": i, "tags": list(tags), "tagged": True}

SHORT = [short(i, 0.9 + 0.2 * i) for i in range(6)]      # 0.9 ~ 1.9 秒
pipe.pool_list = lambda only_tagged=False: [dict(x) for x in SHORT]
s13 = mk_script([CASHEW])                                 # 两句各 3 秒
plan13 = pipe.align({"id": "t10", "folders": [CASHEW]}, s13, CFG)
ratios = [c["dur"] / c["src"] for c in plan13["clips"] if float(c.get("src") or 0) > 0]
mx13 = float(CFG["video"].get("max_slow") or 2.0)
check("一个定格镜头都没有", all(r <= mx13 for r in ratios), str([round(r, 2) for r in ratios]))
check("也不再靠慢放硬凑", all(r <= 1.05 for r in ratios), str([round(r, 2) for r in ratios]))

print("13b) 整池都极短（0.6 秒）→ 宁可变多镜头，也不定格")
TINY = [short(i, 0.6) for i in range(6)]
pipe.pool_list = lambda only_tagged=False: [dict(x) for x in TINY]
s13b = mk_script([CASHEW])
plan13b = pipe.align({"id": "t11", "folders": [CASHEW]}, s13b, CFG)
ratios2 = [c["dur"] / c["src"] for c in plan13b["clips"] if float(c.get("src") or 0) > 0]
check("镜头数变多了", len(plan13b["clips"]) > len(plan13["clips"]),
      "%d vs %d" % (len(plan13b["clips"]), len(plan13["clips"])))
check("仍然没有定格", all(r <= mx13 for r in ratios2), str([round(r, 2) for r in ratios2]))


print("\n结果：" + ("全部通过" if ok else "有失败项"))
sys.exit(0 if ok else 1)
