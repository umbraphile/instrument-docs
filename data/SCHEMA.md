# Схема страницы модуля

Один JSON на группу: `data/<product>/<group>.json`.

```json
{
 "product": "ansys",
 "group": "structure",
 "group_title": "Прочность и динамика",
 "group_note": "одна фраза: что объединяет модули",
 "modules": [
  {
   "id": "static-structural",
   "title": "Static Structural",
   "subtitle": "статика: напряжения и перемещения",
   "icon": "ansys/icon_NewStaticStructural_48x48.png",
   "purpose": "2–3 предложения: какую физику решает, что даёт на выходе.",
   "inputs": ["геометрия", "материал", "закрепления", "нагрузки"],
   "outputs": ["перемещения", "напряжения", "реакции в опорах"],
   "use_when": ["две-четыре конкретные ситуации"],
   "dont_use": [{"text": "чего не делать", "because": "физическая причина и число/оценка"}],
   "example": {"task": "задача владельца", "steps": ["шаг"], "result": "что получится"},
   "associations": ["связь с опытом владельца"],
   "compare": [{"id": "modal", "why": "чем отличается и когда брать его"}],
   "limits": ["допущения решателя"],
   "toolbar": [{"icon": "ansys/icon_mesh_48x48_3.png", "label": "Сетка"}],
   "facts": [{"label": "Решатель", "value": "MAPDL, разреженная матрица"}],
   "links": [{"title": "Ansys Help: Static Structural", "url": "https://ansyshelp.ansys.com/..."}],
   "tags": ["прочность", "статика"]
  }
 ]
}
```

Правила:
- `id` латиницей, уникален в пределах продукта; файлы иконок — реальные пути из `data/icons.json`.
- Русский сухой инженерный: короткие фразы; вставок вида «важно отметить», антитезы «не X, а Y» и эмодзи нет.
- `dont_use` всегда с причиной: физика, размерность, стоимость расчёта.
- `example` — задача из опыта владельца (CubeSat, опора посадки, редуктор, водородная модель, стенд).
- `compare` — 1–3 соседних модуля с объяснением выбора.
- `links` — только официальные домены: `ansyshelp.ansys.com`, `ansys.com`, `docs.kicad.org`,
  `kicad.org`, `docs.knime.com`, `knime.com`, `hub.knime.com`. Ссылка проверяется HTTP-запросом.
- `tags` — 2–5 слов для поиска, нижний регистр.
