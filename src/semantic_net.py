"""Построение и визуализация семантической сети предметной области.

Вариант 30. Система рецептов и кулинарных рекомендаций.
Курсовая работа по дисциплине "Языки инженерии знаний".

Семантическая сеть здесь не самостоятельное представление знаний, а
ПРОЕКЦИЯ базы знаний на Prolog: узлы и дуги не хранятся отдельно, а
выводятся из тех же фактов, что используются логическим выводом
(запрос semantic_net к JSON-API, предикаты net_node/3 и net_edge/4
в kb/json_api.pl). Поэтому сеть не может рассогласоваться с базой
знаний - у них один источник.

Типы дуг соответствуют отношениям предметной области:

    is_a              категория - надкатегория (иерархия понятий)
    belongs_to        продукт - его категория
    has_ingredient    рецепт - входящий продукт
    requires          рецепт - требуемый инвентарь
    forbids           диета - запрещенная категория
    forbids_product   диета - запрещенный продукт
    substitutes       продукт - его заменитель
    incompatible_with продукт - несовместимый продукт

Полная сеть содержит около 140 узлов и 400 дуг, и целиком она
нечитаема. Поэтому строятся три представления: окрестность одного
рецепта, иерархия категорий и обзорная схема всей сети с раскраской
по типам узлов.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

IMAGES_DIR = PROJECT_ROOT / "docs" / "img"
NET_PATH = PROJECT_ROOT / "data" / "semantic_net.json"

NODE_COLORS = {
    "category": "#9bbb59",
    "product": "#4a7ebb",
    "recipe": "#c0504d",
    "equipment": "#8064a2",
    "diet": "#f79646",
}

NODE_TITLES = {
    "category": "категория",
    "product": "продукт",
    "recipe": "рецепт",
    "equipment": "инвентарь",
    "diet": "диета",
}

EDGE_STYLES = {
    "is_a": ("#4d4d4d", "solid"),
    "belongs_to": ("#9bbb59", "solid"),
    "has_ingredient": ("#4a7ebb", "solid"),
    "requires": ("#8064a2", "dashed"),
    "forbids": ("#f79646", "dashed"),
    "forbids_product": ("#f79646", "dotted"),
    "substitutes": ("#17a2b8", "dotted"),
    "incompatible_with": ("#c0504d", "dashdot"),
}

EDGE_TITLES = {
    "is_a": "является разновидностью",
    "belongs_to": "относится к категории",
    "has_ingredient": "содержит ингредиент",
    "requires": "требует инвентарь",
    "forbids": "запрещает категорию",
    "forbids_product": "запрещает продукт",
    "substitutes": "может быть заменен на",
    "incompatible_with": "несовместим с",
}


def load_net(kb: Any | None = None) -> dict[str, Any]:
    """Получить семантическую сеть из базы знаний или из сохраненного среза."""
    if kb is not None:
        response = kb.semantic_net()
        if response.get("ok"):
            NET_PATH.parent.mkdir(parents=True, exist_ok=True)
            NET_PATH.write_text(
                json.dumps(response, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            return response
    if NET_PATH.is_file():
        return json.loads(NET_PATH.read_text(encoding="utf-8"))
    raise RuntimeError("Семантическая сеть недоступна: подключите базу знаний")


def build_graph(net: dict[str, Any]):
    """Собрать направленный граф networkx из описания сети."""
    import networkx as nx

    graph = nx.DiGraph()
    for node in net["nodes"]:
        graph.add_node(node["id"], label=node["label"], kind=node["type"])
    for edge in net["edges"]:
        if edge["from"] in graph and edge["to"] in graph:
            graph.add_edge(edge["from"], edge["to"], kind=edge["type"], label=edge["label"])
    return graph


def net_metrics(net: dict[str, Any]) -> dict[str, Any]:
    """Количественные характеристики сети для пояснительной записки.

    Степень центральности показывает, какие понятия предметной области
    связывают сеть: продукт, входящий в десяток рецептов, и категория,
    через которую проходят диетические запреты, важнее редкой специи.
    На практике это ориентир при расширении базы знаний - добавление
    факта о таком понятии затрагивает больше выводов.
    """
    import networkx as nx

    graph = build_graph(net)
    undirected = graph.to_undirected()

    node_kinds = Counter(data["kind"] for _, data in graph.nodes(data=True))
    edge_kinds = Counter(data["kind"] for _, _, data in graph.edges(data=True))

    degrees = sorted(graph.degree, key=lambda item: item[1], reverse=True)
    top_nodes = [
        {
            "id": node,
            "label": graph.nodes[node]["label"],
            "kind": graph.nodes[node]["kind"],
            "degree": degree,
        }
        for node, degree in degrees[:12]
    ]

    components = list(nx.connected_components(undirected))
    return {
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "node_kinds": dict(node_kinds),
        "edge_kinds": dict(edge_kinds),
        "density": nx.density(graph),
        "mean_degree": sum(degree for _, degree in graph.degree) / max(graph.number_of_nodes(), 1),
        "components": len(components),
        "largest_component": max((len(part) for part in components), default=0),
        "top_nodes": top_nodes,
    }


# =====================================================================
# Визуализация
# =====================================================================


def _prepare_matplotlib():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # Шрифт по умолчанию в matplotlib содержит кириллицу, но при
    # построении графиков с русскими подписями полезно задать его явно:
    # на машине без установленных шрифтов подстановка дает квадраты.
    matplotlib.rcParams["font.family"] = ["DejaVu Sans"]
    matplotlib.rcParams["axes.unicode_minus"] = False
    return plt


def draw_recipe_neighbourhood(
    net: dict[str, Any],
    recipe_id: str = "borsch",
    path: Path | None = None,
) -> Path:
    """Окрестность одного рецепта: ингредиенты, их категории, инвентарь.

    Показывает, как знания о блюде собираются из разных отношений:
    состав дает дуги has_ingredient, принадлежность продуктов
    категориям - belongs_to, иерархия категорий - is_a, требования
    к оборудованию - requires. Именно по этим дугам и идет логический
    вывод при проверке диетических ограничений.
    """
    import networkx as nx

    plt = _prepare_matplotlib()
    graph = build_graph(net)

    if recipe_id not in graph:
        raise ValueError(f"узел {recipe_id} отсутствует в сети")

    # Первый уровень: прямые соседи рецепта.
    first = set(graph.successors(recipe_id))
    # Второй уровень: категории продуктов и их надкатегории.
    second: set[str] = set()
    for node in first:
        if graph.nodes[node]["kind"] == "product":
            for successor in graph.successors(node):
                if graph.nodes[successor]["kind"] == "category":
                    second.add(successor)
    third: set[str] = set()
    for node in second:
        for successor in graph.successors(node):
            if graph.nodes[successor]["kind"] == "category":
                third.add(successor)

    selected = {recipe_id} | first | second | third
    subgraph = graph.subgraph(selected).copy()
    # Дуги замен и несовместимости в окрестности рецепта только
    # загромождают схему: они описывают отношения между продуктами,
    # а не состав блюда.
    for source, target, data in list(subgraph.edges(data=True)):
        if data["kind"] in ("substitutes", "incompatible_with"):
            subgraph.remove_edge(source, target)

    layout = nx.spring_layout(subgraph, k=0.9, iterations=200, seed=7)

    figure, axes = plt.subplots(figsize=(13, 9))
    for kind, color in NODE_COLORS.items():
        nodes = [node for node, data in subgraph.nodes(data=True) if data["kind"] == kind]
        if not nodes:
            continue
        sizes = [1600 if node == recipe_id else 900 for node in nodes]
        nx.draw_networkx_nodes(
            subgraph,
            layout,
            nodelist=nodes,
            node_color=color,
            node_size=sizes,
            alpha=0.9,
            ax=axes,
            label=NODE_TITLES[kind],
        )

    for kind, (color, style) in EDGE_STYLES.items():
        edges = [
            (source, target)
            for source, target, data in subgraph.edges(data=True)
            if data["kind"] == kind
        ]
        if not edges:
            continue
        nx.draw_networkx_edges(
            subgraph,
            layout,
            edgelist=edges,
            edge_color=color,
            style=style,
            width=1.4,
            arrows=True,
            arrowsize=12,
            alpha=0.75,
            ax=axes,
        )

    labels = {node: subgraph.nodes[node]["label"] for node in subgraph}
    nx.draw_networkx_labels(subgraph, layout, labels, font_size=8, ax=axes)

    recipe_label = graph.nodes[recipe_id]["label"]
    axes.set_title(
        f'Фрагмент семантической сети: окрестность блюда "{recipe_label}"',
        fontsize=13,
    )
    axes.legend(loc="lower left", fontsize=9, markerscale=0.35,
                labelspacing=1.1, borderpad=0.8, framealpha=0.9)
    axes.axis("off")
    figure.tight_layout()

    target_path = path or IMAGES_DIR / "semantic_net_recipe.png"
    target_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(target_path, dpi=150)
    plt.close(figure)
    return target_path


def draw_category_hierarchy(net: dict[str, Any], path: Path | None = None) -> Path:
    """Иерархия категорий продуктов - дерево понятий предметной области."""
    import networkx as nx

    plt = _prepare_matplotlib()
    graph = build_graph(net)

    categories = [
        node for node, data in graph.nodes(data=True) if data["kind"] == "category"
    ]
    subgraph = graph.subgraph(categories).copy()
    for source, target, data in list(subgraph.edges(data=True)):
        if data["kind"] != "is_a":
            subgraph.remove_edge(source, target)

    # Дуги направлены от подкатегории к надкатегории; для отрисовки
    # дерева сверху вниз удобнее обратное направление.
    tree = subgraph.reverse(copy=True)
    layout = _hierarchy_layout(tree)

    figure, axes = plt.subplots(figsize=(15, 7))
    nx.draw_networkx_edges(
        tree, layout, edge_color="#808080", width=1.2, arrows=False, ax=axes
    )
    nx.draw_networkx_nodes(
        tree,
        layout,
        node_color=NODE_COLORS["category"],
        node_size=1100,
        alpha=0.9,
        ax=axes,
    )
    labels = {node: tree.nodes[node]["label"] for node in tree}
    nx.draw_networkx_labels(tree, layout, labels, font_size=7, ax=axes)
    axes.set_title("Иерархия категорий продуктов (отношение is_a)", fontsize=13)
    axes.axis("off")
    figure.tight_layout()

    target_path = path or IMAGES_DIR / "semantic_net_categories.png"
    target_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(target_path, dpi=150)
    plt.close(figure)
    return target_path


def _hierarchy_layout(tree) -> dict[str, tuple[float, float]]:
    """Разложить дерево по уровням: корень сверху, листья снизу.

    Штатные раскладки networkx для дерева непригодны: spring_layout
    перемешивает уровни, и иерархия перестает читаться. Поэтому
    координаты считаются вручную: вертикаль задается глубиной узла,
    горизонталь - порядком обхода в глубину.
    """
    import networkx as nx

    roots = [node for node in tree if tree.in_degree(node) == 0]
    layout: dict[str, tuple[float, float]] = {}
    position = [0.0]

    def place(node: str, depth: int) -> float:
        children = sorted(tree.successors(node))
        if not children:
            x = position[0]
            position[0] += 1.0
            layout[node] = (x, -float(depth))
            return x
        xs = [place(child, depth + 1) for child in children]
        x = sum(xs) / len(xs)
        layout[node] = (x, -float(depth))
        return x

    for root in sorted(roots):
        place(root, 0)
        position[0] += 1.0

    if not layout:
        return nx.spring_layout(tree, seed=1)
    return layout


def draw_overview(net: dict[str, Any], path: Path | None = None) -> Path:
    """Обзорная схема всей сети с раскраской по типам узлов."""
    import networkx as nx

    plt = _prepare_matplotlib()
    graph = build_graph(net)
    layout = nx.spring_layout(graph, k=0.35, iterations=120, seed=11)

    figure, axes = plt.subplots(figsize=(15, 11))
    for kind, (color, style) in EDGE_STYLES.items():
        edges = [
            (source, target)
            for source, target, data in graph.edges(data=True)
            if data["kind"] == kind
        ]
        if not edges:
            continue
        nx.draw_networkx_edges(
            graph,
            layout,
            edgelist=edges,
            edge_color=color,
            style=style,
            width=0.5,
            arrows=False,
            alpha=0.35,
            ax=axes,
        )

    for kind, color in NODE_COLORS.items():
        nodes = [node for node, data in graph.nodes(data=True) if data["kind"] == kind]
        if not nodes:
            continue
        sizes = [60 + 18 * graph.degree(node) for node in nodes]
        nx.draw_networkx_nodes(
            graph,
            layout,
            nodelist=nodes,
            node_color=color,
            node_size=sizes,
            alpha=0.85,
            linewidths=0,
            ax=axes,
            label=f"{NODE_TITLES[kind]} ({len(nodes)})",
        )

    # Подписываются только узлы высокой степени: подписать все
    # 140 узлов нельзя, схема станет нечитаемой.
    important = sorted(graph.degree, key=lambda item: item[1], reverse=True)[:22]
    labels = {node: graph.nodes[node]["label"] for node, _ in important}
    nx.draw_networkx_labels(graph, layout, labels, font_size=7, ax=axes)

    axes.set_title(
        f"Семантическая сеть предметной области: "
        f"{graph.number_of_nodes()} узлов, {graph.number_of_edges()} дуг\n"
        f"(подписаны узлы наибольшей степени)",
        fontsize=13,
    )
    axes.legend(loc="lower left", fontsize=9, markerscale=0.35,
                labelspacing=1.1, borderpad=0.8, framealpha=0.9)
    axes.axis("off")
    figure.tight_layout()

    target_path = path or IMAGES_DIR / "semantic_net_overview.png"
    target_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(target_path, dpi=150)
    plt.close(figure)
    return target_path


def draw_diet_restrictions(net: dict[str, Any], path: Path | None = None) -> Path:
    """Схема диетических запретов: диеты, категории и продукты.

    Схема показывает экономию, которую дает запрет на уровне категории:
    одна дуга forbids от веганской диеты к категории "животный белок"
    закрывает все мясо, птицу, рыбу, морепродукты и яйца, тогда как
    перечисление продуктов потребовало бы десятка дуг.
    """
    import networkx as nx

    plt = _prepare_matplotlib()
    graph = build_graph(net)

    diets = [node for node, data in graph.nodes(data=True) if data["kind"] == "diet"]
    selected = set(diets)
    for diet in diets:
        for target in graph.successors(diet):
            selected.add(target)
            if graph.nodes[target]["kind"] == "category":
                for node, data in graph.nodes(data=True):
                    if data["kind"] == "product" and graph.has_edge(node, target):
                        selected.add(node)

    subgraph = graph.subgraph(selected).copy()
    for source, target, data in list(subgraph.edges(data=True)):
        if data["kind"] not in ("forbids", "forbids_product", "belongs_to", "is_a"):
            subgraph.remove_edge(source, target)

    layout = nx.spring_layout(subgraph, k=0.8, iterations=200, seed=13)

    figure, axes = plt.subplots(figsize=(14, 9))
    for kind, (color, style) in EDGE_STYLES.items():
        edges = [
            (source, target)
            for source, target, data in subgraph.edges(data=True)
            if data["kind"] == kind
        ]
        if not edges:
            continue
        nx.draw_networkx_edges(
            subgraph,
            layout,
            edgelist=edges,
            edge_color=color,
            style=style,
            width=1.3,
            arrows=True,
            arrowsize=11,
            alpha=0.7,
            ax=axes,
        )
    for kind, color in NODE_COLORS.items():
        nodes = [node for node, data in subgraph.nodes(data=True) if data["kind"] == kind]
        if not nodes:
            continue
        sizes = [1400 if kind == "diet" else 700 for _ in nodes]
        nx.draw_networkx_nodes(
            subgraph,
            layout,
            nodelist=nodes,
            node_color=color,
            node_size=sizes,
            alpha=0.9,
            ax=axes,
            label=NODE_TITLES[kind],
        )
    labels = {node: subgraph.nodes[node]["label"] for node in subgraph}
    nx.draw_networkx_labels(subgraph, layout, labels, font_size=7, ax=axes)
    axes.set_title(
        "Диетические ограничения в семантической сети:\n"
        "запрет категории распространяется на все вложенные продукты",
        fontsize=13,
    )
    axes.legend(loc="lower left", fontsize=9, markerscale=0.35,
                labelspacing=1.1, borderpad=0.8, framealpha=0.9)
    axes.axis("off")
    figure.tight_layout()

    target_path = path or IMAGES_DIR / "semantic_net_diets.png"
    target_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(target_path, dpi=150)
    plt.close(figure)
    return target_path


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    try:
        from prolog_bridge import KnowledgeBase

        kb = KnowledgeBase()
        net = load_net(kb)
        print("Семантическая сеть получена из базы знаний.")
    except Exception as error:
        print(f"База знаний недоступна ({error}), используется сохраненный срез.")
        net = load_net(None)

    metrics = net_metrics(net)
    print()
    print(f"Узлов: {metrics['nodes']}, дуг: {metrics['edges']}")
    print(f"Плотность: {metrics['density']:.4f}, средняя степень: {metrics['mean_degree']:.2f}")
    print(f"Компонент связности: {metrics['components']}, "
          f"наибольшая содержит {metrics['largest_component']} узлов")
    print()
    print("Узлы по типам:")
    for kind, count in sorted(metrics["node_kinds"].items(), key=lambda kv: -kv[1]):
        print(f"  {NODE_TITLES.get(kind, kind):<14}{count}")
    print()
    print("Дуги по типам отношений:")
    for kind, count in sorted(metrics["edge_kinds"].items(), key=lambda kv: -kv[1]):
        print(f"  {EDGE_TITLES.get(kind, kind):<26}{count}")
    print()
    print("Понятия наибольшей степени связности:")
    for row in metrics["top_nodes"]:
        print(f"  {row['label']:<26}{NODE_TITLES.get(row['kind'], row['kind']):<12}{row['degree']}")

    metrics_path = PROJECT_ROOT / "data" / "semantic_net_metrics.json"
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print()
    print(f"Метрики сохранены: {metrics_path}")

    for builder in (
        draw_overview,
        draw_category_hierarchy,
        draw_diet_restrictions,
    ):
        path = builder(net)
        print(f"Схема сохранена:   {path}")
    path = draw_recipe_neighbourhood(net, "borsch")
    print(f"Схема сохранена:   {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
