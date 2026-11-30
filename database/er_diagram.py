"""
er_diagram.py
Genera il diagramma Entita'-Relazione del database SQLite leggendo lo schema
(tabelle, colonne, chiavi primarie e chiavi esterne) direttamente dal file.
Richiede Graphviz (comando `dot`). Uso: python er_diagram.py LatinAlps_v9.2.sqlite ER_LatinAlps
"""
import sys, sqlite3, subprocess, html

DB = sys.argv[1] if len(sys.argv) > 1 else 'LatinAlps_v9.2.sqlite'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'ER_LatinAlps'
con = sqlite3.connect(DB)

GROUPS = {
    'Gerarchia tassonomica': (['family', 'genus', 'taxon'], '#2a7562', '#e3f1ec'),
    'Provenienza': (['source_dataset', 'taxon_source'], '#6b6b6b', '#f0f0f0'),
    'Uso alimentare': (['edible_source', 'edible_evidence'], '#c45a1c', '#fdeadf'),
    'IUCN Red List': (['iucn_assessment', 'iucn_ecology', 'iucn_threat', 'iucn_use_trade', 'iucn_habitat',
                       'iucn_stress', 'iucn_growth_form', 'iucn_threat_class', 'iucn_use_class',
                       'iucn_habitat_class', 'iucn_stress_class', 'iucn_growth_form_class'], '#1f5fa8', '#e2ecf8'),
    'CITES / Species+': (['cites'], '#7a4fb5', '#efe8f8'),
    'WCFP': (['wcfp_info', 'wcfp_distribution', 'wcfp_homonym'], '#9a7b00', '#fbf3d6'),
}
MAX_COLS = 9  # le tabelle larghe mostrano solo le colonne chiave + le prime


def table_node(t, color, fill):
    cols = con.execute(f'PRAGMA table_info({t})').fetchall()
    fks = {r[3] for r in con.execute(f'PRAGMA foreign_key_list({t})')}
    n = con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]
    rows = [f'<tr><td bgcolor="{color}" colspan="2"><font color="white"><b>{t}</b></font>'
            f'<font color="white" point-size="9">  ({n:,} righe)</font></td></tr>'.replace(',', '.')]
    shown = [c for c in cols if c[5] or c[1] in fks] + [c for c in cols if not (c[5] or c[1] in fks)]
    for c in shown[:MAX_COLS]:
        key = ('PK ' if c[5] else '') + ('FK' if c[1] in fks else '')
        name = f'<b>{c[1]}</b>' if c[5] else (f'<i>{c[1]}</i>' if c[1] in fks else c[1])
        rows.append(f'<tr><td align="left" bgcolor="{fill}" port="{c[1]}">{name}</td>'
                    f'<td align="left" bgcolor="{fill}"><font color="#555555" point-size="9">{c[2] or ""} {key}</font></td></tr>')
    if len(shown) > MAX_COLS:
        rows.append(f'<tr><td colspan="2" bgcolor="{fill}"><font point-size="9" color="#555555">... altre {len(shown) - MAX_COLS} colonne</font></td></tr>')
    return f'"{t}" [label=<<table border="0" cellborder="1" cellspacing="0" cellpadding="3">{"".join(rows)}</table>>];'


lines = ['digraph ER {', 'graph [rankdir=TB, splines=true, nodesep=0.35, ranksep=0.8, fontname="Helvetica", '
         'label="Diagramma E-R del database LatinAlps (SQLite, v9.2)", labelloc=t, fontsize=20];',
         'node [shape=plain, fontname="Helvetica", fontsize=10];',
         'edge [fontname="Helvetica", fontsize=9, color="#555555", arrowhead=crow, arrowtail=none, dir=both];']
for i, (g, (tabs, color, fill)) in enumerate(GROUPS.items()):
    lines.append(f'subgraph cluster_{i} {{ label="{g}"; style="rounded"; color="{color}"; fontcolor="{color}"; fontsize=13;')
    for t in tabs:
        lines.append(table_node(t, color, fill))
    lines.append('}')

# relazioni dalle chiavi esterne; cardinalita' 1:1 se la FK coincide con la PK
for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'"):
    pk = [c[1] for c in con.execute(f'PRAGMA table_info({t})') if c[5]]
    fk_groups = {}
    for r in con.execute(f'PRAGMA foreign_key_list({t})'):
        fk_groups.setdefault(r[0], []).append(r)
    for fk in fk_groups.values():
        parent = fk[0][2]
        src_cols = [r[3] for r in fk]
        one_to_one = sorted(src_cols) == sorted(pk) or (len(src_cols) == 1 and pk == src_cols)
        if t == 'iucn_ecology':
            one_to_one = True   # al massimo una riga di ecologia per registrazione
        label = '1:1' if one_to_one else '1:N'
        head = 'tee' if one_to_one else 'crow'
        lines.append(f'"{parent}":"{fk[0][4] or src_cols[0]}" -> "{t}":"{src_cols[0]}" '
                     f'[label="{label}", arrowhead={head}, arrowtail=tee];')
lines.append('}')
open(OUT + '.dot', 'w', encoding='utf-8').write('\n'.join(lines))
for fmt in ('svg', 'png', 'pdf'):
    subprocess.run(['dot', f'-T{fmt}', '-Gdpi=200', OUT + '.dot', '-o', f'{OUT}.{fmt}'], check=True)
print('Creati', OUT + '.svg/.png/.pdf')
