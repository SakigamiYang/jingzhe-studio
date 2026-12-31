"""Read-only, client-side script reference."""
import streamlit as st

from script import ACTIONS, CARD_FIELDS, EMOTIONS
from subtitles import LIMIT

EXAMPLES = {
    "对比": "[对比:重读|看着书复习|回忆|合上书复述]",
    "列表": "[列表:阅读|默写|核对]",
    "引用": "[引用:先试着回忆。|惊蛰]",
    "来源": "[来源:惊蛰工作室使用说明|单句配音]",
}


def syntax_help():
    # Keep both navigation levels local to the browser, even for invalid drafts.
    with st.popover("语法速查", icon=":material/menu_book:", on_change="ignore"):
        basics, acting, cards, math, charts = st.tabs(
            ["写法", "表演", "卡片", "公式", "图表"], on_change="ignore")
        with basics:
            st.markdown(f"""**标签写在对应台词前，不会被读出。**

用半角方括号，冒号中英文均可。多个标签可以紧挨着写。换行分句，单行可容纳 {LIMIT} 个全宽汉字，英文和数字按字宽计算，长句会自动拆分。""")
            st.code("""[表情:疑惑]为什么读完就忘？
[停顿:0.5][动作:点头][关键词:主动回忆]试试主动回忆。
[重置]先把书合上。""", language=None, wrap_lines=True)
            st.markdown("""`[清屏]` 只移除卡片，保留表情和语速。

`[重置]` 清屏、恢复自动表情和动作、语速回到 0.9 倍。换行不会重置。""")
            st.markdown("""**读音**　`[读音:惊蛰 Studio]Jingzhe Studio`

在「本句配音」填写完整读法即可。读音写在所有标签后，只读同一行紧跟的第一句，字幕仍显示原文。配音上限 48 字，字幕须放得下一行（14 个汉字宽）。清空配音或通过单句编辑改字幕可恢复自动读音。""")
            st.markdown("""**术语**　`[术语:数学大一统|Lean paranoid]`

每项 2–14 字，半角竖线分隔。标签放在稿首即可，全稿生效，不显示也不朗读。程序还会从关键词、列表、对比标题、来源名称和引号中自动找词。手动换行优先。""")
        with acting:
            st.markdown(f"""**表情**　`[表情:认真]` 持续到切换或重置。指定表情后不再自动安排动作。

{'、'.join(EMOTIONS)}

**动作**　`[动作:歪头]` 仅执行一次，同一句前只能指定一个动作。

{'、'.join(ACTIONS)}

**语速**　默认 0.9 倍，支持 0.5–2 倍。用 `[语速:1]` 切到原速，`[语速:0.9]` 恢复默认。

**停顿**　`[停顿:0.5]` 支持 0–60 秒。放在上一句之后、新卡片之前，避免提前显示答案。""")
        with cards:
            st.markdown("同一时间显示一张，跨句和停顿保留，直到换卡、清屏或重置。用半角竖线分隔字段。")
            st.caption("列表每项一句，对比左右各一句，卡片自动逐项出现。句数不一致时快速展开。停顿与自动拆分的续句不计步。")
            st.markdown("**关键词**　`[关键词:主动回忆]`")
            st.caption("联网研究自动将来源编号转换为短卡，完整题名和链接在发布区。可点「插入研究来源」添加同一张卡。手写仍使用下方普通来源格式。")
            for kind, (required, specs) in CARD_FIELDS.items():
                limits = "、".join(f"{label} ≤ {size} 字" + ("（选填）" if i >= required else "")
                                  for i, (label, size) in enumerate(specs))
                st.markdown(f"**{kind}**　`{EXAMPLES[kind]}`")
                st.caption(limits)
            st.markdown("**本地素材**　先上传，再写 `[图片:示意图.png]` 或 `[代码:demo.py]`。代码限 1–9 行。两行以上非空代码按每行一句讲解，数量匹配时逐行高亮。")
        with math:
            st.markdown(r"""**单个公式**　使用 KaTeX，不加美元符号，反斜杠只写一次。简单等式右侧自动突出，两句讲解时随第二句高亮。

`[公式:\frac{1}{2}+\frac{1}{2}=1]`

**分步推导**　用 `=>` 隔开 2–3 步。每步对应一句，句数不一致时按展示时间均分。""")
            st.code("""[推导:2x+4=10=>2x=6=>x=3]先看这个方程。
两边同时减四。
再同时除以二。
[清屏]答案是三。""", language=None, wrap_lines=True)
        with charts:
            st.markdown("""选择「标签类型 → 图表」，粘贴两列数据并预览。视频中柱子从零生长，折线逐段绘制。每个数据点一句，句数不一致时快速展开。也可以直接写标签。

**格式**　图名后依次填写标题、单位、类别和数值。没有单位也要保留两根竖线。""")
            st.code("""[柱状图:阅读时间|分钟|周一:10|周二:15|周三:20]
[折线图:访问量||一月:120|二月:180]""", language=None, wrap_lines=True)
            st.caption("每张图 2–6 个不同类别。标题最多 14 字，单位 5 字，类别 6 字，数值含符号和小数点最多 8 位。")
