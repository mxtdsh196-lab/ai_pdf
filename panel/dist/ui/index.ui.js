"use strict";
// PDF 排版面板：管理 ai_pdf 的预选方案（prompt 排版提示词 + params 参数）
// 数据源：ai_pdf:pdf_presets (action=list/save/delete)
Object.defineProperty(exports, "__esModule", { value: true });

const CURRENT_FILE = "/sdcard/Download/Operit/projects/ai-pdf/current_preset.txt";
const CARD = { fillMaxWidth: true, shape: { cornerRadius: 10 }, containerColor: "surfaceVariant", alpha: 0.5 };

const THEMES = [
    ["", "不指定"], ["report", "报告"], ["handout", "讲义"], ["resume", "简历"],
    ["editorial", "杂志"], ["minimal", "极简"], ["certificate", "证书"], ["slide", "幻灯片"]
];
const PALETTES = [
    ["blue", "蓝"], ["ink", "墨黑"], ["forest", "森绿"],
    ["clay", "陶土"], ["plum", "梅紫"], ["gold", "金曜"]
];

function st(ctx, key, init) {
    const r = ctx.useState(key, init);
    return { v: r[0], set: r[1] };
}
function card(ctx, kids) {
    return ctx.UI.Surface(CARD, [
        ctx.UI.Column({ fillMaxWidth: true, padding: { horizontal: 14, vertical: 12 }, spacing: 10 }, kids)
    ]);
}
function head(ctx, icon, text) {
    return ctx.UI.Row({ verticalAlignment: "center" }, [
        ctx.UI.Icon({ name: icon, tint: "primary", size: 20 }),
        ctx.UI.Spacer({ width: 8 }),
        ctx.UI.Text({ text: text, style: "titleMedium", fontWeight: "bold", color: "primary" })
    ]);
}
function tip(ctx, t) {
    return ctx.UI.Text({ text: t, style: "bodySmall", color: "onSurface" });
}
function pstr(s) {
    try { return String(s == null ? "" : s); } catch (e) { return ""; }
}
function chipGroup(ctx, list, cur, onPick) {
    return ctx.UI.Row({ spacing: 6, padding: { vertical: 2 } }, list.map(function (p) {
        const on = cur === p[0];
        return ctx.UI.Button({
            onClick: function () { onPick(p[0]); },
            containerColor: on ? "primary" : "surfaceVariant"
        }, [ctx.UI.Text({ text: p[1], color: on ? "onPrimary" : "onSurface" })]);
    }));
}

function Screen(ctx) {
    const list = st(ctx, "pp_list", "");
    const cur = st(ctx, "pp_cur", "");
    const msg = st(ctx, "pp_msg", "");
    const loaded = st(ctx, "pp_loaded", false);

    // 新建/编辑表单
    const nameV = st(ctx, "pp_name", "");
    const aliasV = st(ctx, "pp_alias", "");
    const promptV = st(ctx, "pp_prompt", "");
    const noteV = st(ctx, "pp_note", "");
    const themeV = st(ctx, "pp_theme", "");
    const palV = st(ctx, "pp_palette", "blue");
    const marginV = st(ctx, "pp_margin", "");
    const sizeV = st(ctx, "pp_size", "");
    const pageV = st(ctx, "pp_page", "");
    const extraV = st(ctx, "pp_extra", "{}");
    const editingV = st(ctx, "pp_editing", "");

    async function refresh() {
        try {
            const r = await ctx.callTool("ai_pdf:pdf_presets", { action: "list" });
            const data = (r && r.data !== undefined) ? r.data : r;
            const arr = (data && data.presets) || [];
            list.set(JSON.stringify(arr));
            try {
                const f = await Tools.Files.read(CURRENT_FILE);
                cur.set(String((f && f.content) || "").trim());
            } catch (e) { }
            msg.set("共 " + arr.length + " 个方案");
        } catch (e) {
            msg.set("读取失败：" + pstr(e && e.message ? e.message : e));
        }
    }

    function fillForm(p) {
        editingV.set(p.name || "");
        nameV.set(p.name || "");
        aliasV.set((p.aliases || []).join(","));
        promptV.set(p.prompt || "");
        noteV.set(p.note || "");
        const kvs = p.params || {};
        themeV.set(String(kvs.theme || ""));
        palV.set(String(kvs.palette || "blue"));
        marginV.set(String(kvs.margin || ""));
        sizeV.set(String(kvs.base_size || ""));
        pageV.set(String(kvs.page_size || ""));
        const rest = {};
        Object.keys(kvs).forEach(function (k) {
            if (["theme", "palette", "margin", "base_size", "page_size"].indexOf(k) < 0) rest[k] = kvs[k];
        });
        extraV.set(JSON.stringify(rest));
        msg.set("已载入「" + (p.name || "") + "」，改完点保存会覆盖同名方案");
    }

    async function save() {
        const nm = nameV.v.trim();
        if (!nm) { msg.set("方案名不能为空"); return; }
        let rest = {};
        try { rest = JSON.parse(extraV.v || "{}"); } catch (e) { msg.set("高级参数不是合法 JSON"); return; }
        const params = Object.assign({}, rest);
        if (themeV.v) params.theme = themeV.v;
        if (palV.v) params.palette = palV.v;
        if (marginV.v.trim()) params.margin = marginV.v.trim();
        if (sizeV.v.trim()) params.base_size = sizeV.v.trim();
        if (pageV.v.trim()) params.page_size = pageV.v.trim();
        try {
            await ctx.callTool("ai_pdf:pdf_presets", {
                action: "save", name: nm, aliases: aliasV.v || "",
                params: JSON.stringify(params), prompt: promptV.v || "", note: noteV.v || ""
            });
            msg.set("已保存：" + nm);
            await refresh();
        } catch (e) { msg.set("保存失败：" + pstr(e && e.message ? e.message : e)); }
    }

    async function del(nm) {
        try {
            await ctx.callTool("ai_pdf:pdf_presets", { action: "delete", name: nm });
            msg.set("已删除：" + nm);
            await refresh();
        } catch (e) { msg.set("删除失败：" + pstr(e && e.message ? e.message : e)); }
    }

    async function activate(nm) {
        try {
            await Tools.Files.write(CURRENT_FILE, nm, false, "android");
            cur.set(nm);
            msg.set("当前方案：" + nm);
        } catch (e) { msg.set("写入失败：" + pstr(e && e.message ? e.message : e)); }
    }

    let items = [];
    try { items = JSON.parse(list.v || "[]"); } catch (e) { items = []; }

    const blocks = [];
    blocks.push(card(ctx, [
        head(ctx, "folder", "预选方案"),
        tip(ctx, "对话里说「用方案一」→ AI 按方案的提示词排版 + 参数出 PDF。"),
        ctx.UI.Row({ spacing: 8 }, [
            ctx.UI.Button({ text: "刷新", onClick: function () { return refresh(); } }),
            ctx.UI.Button({ text: "清空当前方案", onClick: function () {
                try { Tools.Files.write(CURRENT_FILE, "", false, "android"); cur.set(""); msg.set("已清空"); }
                catch (e) { msg.set("清空失败"); }
            } })
        ]),
        ctx.UI.Text({ text: "当前方案：" + (cur.v || "（未设置）"), style: "bodyMedium", fontWeight: "bold" })
    ]));

    if (items.length === 0) {
        blocks.push(card(ctx, [tip(ctx, "还没有方案。在下面「新建方案」填名字、选主题、写提示词，再保存。")]));
    }

    items.forEach(function (p) {
        const nm = pstr(p.name);
        const ps = p.params || {};
        const isCur = cur.v === nm;
        blocks.push(card(ctx, [
            ctx.UI.Text({ text: (isCur ? "✓ " : "") + nm, style: "titleMedium", fontWeight: "bold" }),
            tip(ctx, "主题 " + (ps.theme ? pstr(ps.theme) : "不指定(走默认)") + " / 配色 " + pstr(ps.palette) + (ps.page_size ? " / " + pstr(ps.page_size) : "")),
            p.prompt ? tip(ctx, "提示词：" + pstr(p.prompt).slice(0, 90)) : tip(ctx, "（无提示词）"),
            p.note ? tip(ctx, "备注：" + pstr(p.note)) : tip(ctx, ""),
            ctx.UI.Row({ spacing: 8 }, [
                ctx.UI.Button({ text: isCur ? "已设当前" : "设为当前", onClick: function () { return activate(nm); } }),
                ctx.UI.Button({ text: "载入编辑", onClick: function () { fillForm(p); } }),
                ctx.UI.Button({ text: "删除", onClick: function () { return del(nm); } })
            ])
        ]));
    });

    blocks.push(card(ctx, [
        head(ctx, "add", editingV.v ? ("编辑：" + editingV.v) : "新建方案"),
        ctx.UI.TextField({ label: "方案名", value: nameV.v, onValueChange: nameV.set, singleLine: true }),
        ctx.UI.TextField({ label: "别名（逗号分隔，如：方案1,导数讲义）", value: aliasV.v, onValueChange: aliasV.set, singleLine: true }),
        tip(ctx, "主题（可选，不选走默认 report）"),
        chipGroup(ctx, THEMES, themeV.v, function (k) { themeV.set(k); }),
        tip(ctx, "配色"),
        chipGroup(ctx, PALETTES, palV.v, function (k) { palV.set(k); }),
        ctx.UI.TextField({ label: "页边距（如 12mm 11mm，留空用主题默认）", value: marginV.v, onValueChange: marginV.set, singleLine: true }),
        ctx.UI.TextField({ label: "正文字号（如 10pt）", value: sizeV.v, onValueChange: sizeV.set, singleLine: true }),
        ctx.UI.TextField({ label: "纸张（a4/b5/a5/letter，留空用 a4）", value: pageV.v, onValueChange: pageV.set, singleLine: true }),
        tip(ctx, "提示词（给 AI 的排版规则，如「减少留白、能并排就并排、横排版」）"),
        ctx.UI.TextField({ label: "排版提示词", value: promptV.v, onValueChange: promptV.set, minLines: 3, maxLines: 8 }),
        ctx.UI.TextField({ label: "备注", value: noteV.v, onValueChange: noteV.set, singleLine: true }),
        ctx.UI.TextField({ label: "高级参数 JSON（其他 make_pdf 参数，如 leading/font_body）", value: extraV.v, onValueChange: extraV.set, minLines: 2, maxLines: 5 }),
        ctx.UI.Button({ text: "保存方案", fillMaxWidth: true, onClick: function () { return save(); } })
    ]));

    blocks.push(card(ctx, [
        ctx.UI.Text({ text: msg.v || "", style: "bodySmall", color: "primary" })
    ]));

    return ctx.UI.LazyColumn({ fillMaxSize: true, padding: 16, spacing: 12, onLoad: function () {
        if (loaded.v) return;
        loaded.set(true);
        return refresh();
    } }, blocks);
}
exports.default = Screen;
