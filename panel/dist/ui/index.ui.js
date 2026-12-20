"use strict";
// PDF 排版面板：管理 ai_pdf 的预选方案
// 数据源：ai_pdf:pdf_presets (action=list/save/delete)
// 当前选中的方案存本地文件（面板自己管理）
Object.defineProperty(exports, "__esModule", { value: true });

const CURRENT_FILE = "/sdcard/Download/Operit/projects/ai-pdf/current_preset.txt";
const CARD = { fillMaxWidth: true, shape: { cornerRadius: 10 }, containerColor: "surfaceVariant", alpha: 0.5 };

function st(ctx, key, init) {
    const r = ctx.useState(key, init);
    return { v: r[0], set: r[1], key: key };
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
function proto(s) {
    try { return String(s || ""); } catch (e) { return ""; }
}

function Screen(ctx) {
    const list = st(ctx, "pp_list", "");
    const cur = st(ctx, "pp_cur", "");
    const msg = st(ctx, "pp_msg", "");
    const nameV = st(ctx, "pp_name", "");
    const aliasV = st(ctx, "pp_alias", "");
    const paramsV = st(ctx, "pp_params", "{}");
    const noteV = st(ctx, "pp_note", "");
    const loaded = st(ctx, "pp_loaded", false);
    const editName = st(ctx, "pp_editname", "");

    async function refresh() {
        try {
            const r = await ctx.callTool("ai_pdf:pdf_presets", { action: "list" });
            let data = r;
            if (r && r.data !== undefined) data = r.data;
            if (r && r.success === false && !data) { msg.set("读取失败：" + proto(r.error || r)); return; }
            const arr = (data && data.presets) || [];
            list.set(JSON.stringify(arr));
            try {
                const f = await Tools.Files.read(CURRENT_FILE);
                cur.set(String((f && f.content) || "").trim());
            } catch (e) { }
            msg.set("共 " + arr.length + " 个方案");
        } catch (e) {
            msg.set("读取失败：" + proto(e && e.message ? e.message : e));
        }
    }

    async function save() {
        const nm = nameV.v.trim();
        if (!nm) { msg.set("方案名不能为空"); return; }
        let pj = {};
        try { pj = JSON.parse(paramsV.v || "{}"); } catch (e) { msg.set("params 不是合法 JSON"); return; }
        try {
            const r = await ctx.callTool("ai_pdf:pdf_presets", {
                action: "save", name: nm, aliases: aliasV.v || "",
                params: JSON.stringify(pj), note: noteV.v || ""
            });
            msg.set("已保存：" + nm);
            await refresh();
        } catch (e) { msg.set("保存失败：" + proto(e && e.message ? e.message : e)); }
    }

    async function del(nm) {
        try {
            await ctx.callTool("ai_pdf:pdf_presets", { action: "delete", name: nm });
            msg.set("已删除：" + nm);
            await refresh();
        } catch (e) { msg.set("删除失败：" + proto(e && e.message ? e.message : e)); }
    }

    async function activate(nm) {
        try {
            await Tools.Files.write(CURRENT_FILE, nm, false, "android");
            cur.set(nm);
            msg.set("当前方案设为：" + nm);
        } catch (e) { msg.set("写入失败：" + proto(e && e.message ? e.message : e)); }
    }

    let items = [];
    try { items = JSON.parse(list.v || "[]"); } catch (e) { items = []; }

    const blocks = [];
    blocks.push(card(ctx, [
        head(ctx, "folder", "预选方案"),
        tip(ctx, "方案里存的是一组 make_pdf 参数（theme/palette/page_size/字体/边距...）。对话里说「用方案一」AI 会按它出 PDF。"),
        ctx.UI.Row({ spacing: 8 }, [
            ctx.UI.Button({ text: "刷新列表", onClick: function () { return refresh(); } }),
            ctx.UI.Button({ text: "关闭当前方案", onClick: function () {
                try { Tools.Files.write(CURRENT_FILE, "", false, "android"); cur.set(""); msg.set("已清空当前方案"); }
                catch (e) { msg.set("清空失败：" + proto(e)); }
            } })
        ]),
        ctx.UI.Text({ text: "当前方案：" + (cur.v || "（未设置）"), style: "bodyMedium", fontWeight: "bold" }),
        tip(ctx, "下面每一条点「设为当前」就把它写进 current_preset.txt")
    ]));

    if (items.length === 0) {
        blocks.push(card(ctx, [
            tip(ctx, "还没有预选方案。在下面「新建方案」里填一个名字（如「方案一」）然后保存。")
        ]));
    }

    for (let i = 0; i < items.length; i++) {
        const p = items[i] || {};
        const nm = String(p.name || "");
        const as = (p.aliases || []).join(", ");
        const ps = JSON.stringify(p.params || {});
        const isCur = cur.v === nm;
        blocks.push(card(ctx, [
            ctx.UI.Text({ text: (isCur ? "✓ " : "") + nm, style: "titleMedium", fontWeight: "bold" }),
            tip(ctx, "别名：" + (as || "（无）")),
            tip(ctx, "参数：" + ps),
            p.note ? tip(ctx, "备注：" + p.note) : tip(ctx, ""),
            ctx.UI.Row({ spacing: 8 }, [
                ctx.UI.Button({ text: isCur ? "已设为当前" : "设为当前", onClick: function () { return activate(nm); } }),
                ctx.UI.Button({ text: "删除", onClick: function () { return del(nm); } })
            ])
        ]));
    }

    blocks.push(card(ctx, [
        head(ctx, "add", "新建方案"),
        ctx.UI.TextField({ label: "方案名", value: nameV.v, onValueChange: nameV.set, singleLine: true }),
        ctx.UI.TextField({ label: "别名（逗号分隔，如：方案1,导数讲义）", value: aliasV.v, onValueChange: aliasV.set, singleLine: true }),
        ctx.UI.TextField({ label: "参数 JSON", value: paramsV.v, onValueChange: paramsV.set, minLines: 2, maxLines: 6 }),
        ctx.UI.TextField({ label: "备注", value: noteV.v, onValueChange: noteV.set, singleLine: true }),
        tip(ctx, "例：{\"theme\":\"handout\",\"palette\":\"ink\",\"page_size\":\"b5\"}"),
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
