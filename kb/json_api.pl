% =====================================================================
% json_api.pl
% Вариант 30. Система рецептов и кулинарных рекомендаций
%
% Назначение файла: интерфейсный слой между логическим ядром на Prolog
% и прикладным слоем на Python.
%
% ПОЧЕМУ ИМЕННО JSON. Прямая передача составных термов Prolog в Python
% через PySWIP работает только для простых случаев: атомов, чисел и
% плоских списков. Структура вида
%     card(borsch, 'Борщ', russian, 120, long, medium, 6, 120, 85.0,
%          components(1.0, 1.0, 1.0, 0.0, 1.0, 0.0), [], [], [], balanced, [])
% приходит в Python строкой с текстовым представлением терма, и
% прикладной код вынужден разбирать ее регулярными выражениями.
% Такой разбор ломается при любом изменении арности терма и тихо
% портит данные при появлении в них запятых и кавычек.
%
% Поэтому результат вывода сериализуется в JSON на стороне Prolog
% штатной библиотекой library(http/json), а Python получает готовый
% словарь. Граница между подсистемами становится явной и устойчивой
% к изменениям: добавление поля в карточку рекомендации не требует
% правки разбора на стороне Python.
%
% Направление "из Python в Prolog" устроено иначе: туда передаются
% только простые цели установки профиля (set_pantry/1, set_diets/1
% и подобные), все аргументы которых - идентификаторы из латиницы
% и числа. Для них текстовое представление однозначно, и сериализация
% не нужна.
% =====================================================================
:- encoding(utf8).

:- use_module(library(http/json)).

% Предложения api_result/2 перемежаются вспомогательными предикатами,
% относящимися к соответствующему запросу: так каждый запрос читается
% вместе со своими помощниками. Директива ниже сообщает компилятору,
% что это сделано сознательно.
:- discontiguous api_result/2.

% =====================================================================
% ТОЧКА ВХОДА
% =====================================================================

% api(+Запрос, -JsonАтом)
% Единственный предикат, который вызывает Python-слой для получения
% данных. Все ошибки перехватываются и возвращаются как JSON-объект
% с полем error: исключение, вылетевшее в PySWIP, превращается
% в неинформативное PrologError на стороне Python, тогда как
% текстовое описание ошибки можно показать пользователю.
api(Request, Json) :-
    catch(once(api_result(Request, Dict)),
          Error,
          ( error_text(Error, Text),
            Dict = _{ok: false, error: Text} )),
    % json_write_dict/3, в отличие от atom_json_term/3, выводит атомы
    % true, false и null как литералы JSON, а не как строки. Иначе
    % поле ok приходило бы в Python строкой "true", и проверка
    % if response["ok"] была бы истинной даже при ответе false.
    with_output_to(atom(Json), json_write_dict(current_output, Dict, [width(0)])).

% error_text(+Исключение, -Текст)
% Текстовое представление исключения. Обертка once/1 выше нужна
% не только ради производительности: последнее предложение
% api_result/2 - универсальное, и без отсечения каждый корректный
% запрос давал бы вторым решением ответ "неизвестный запрос API".
error_text(Error, Text) :-
    format(atom(Text), '~p', [Error]).

% =====================================================================
% СЛУЖЕБНЫЕ ПРЕОБРАЗОВАНИЯ В СЛОВАРИ
% =====================================================================

% named(+Ид, +Наименование, -Словарь)
named(Id, Name, _{id: Id, name: Name}).

% product_ref(+Продукт, -Словарь) - краткая ссылка на продукт.
product_ref(Product, Dict) :-
    product_name(Product, Name),
    named(Product, Name, Dict).

product_refs(Products, Dicts) :-
    maplist(product_ref, Products, Dicts).

% equipment_ref(+Инвентарь, -Словарь)
equipment_ref(Eq, Dict) :-
    equipment_name(Eq, Name),
    named(Eq, Name, Dict).

equipment_refs(List, Dicts) :-
    maplist(equipment_ref, List, Dicts).

% recipe_ref(+Рецепт, -Словарь)
recipe_ref(Recipe, Dict) :-
    recipe_name(Recipe, Name),
    named(Recipe, Name, Dict).

% product_full(+Продукт, -Словарь) - полное описание продукта.
product_full(Product, Dict) :-
    product(Product, Name, Category, ShelfLife, Kcal, Seasons),
    category_name(Category, CategoryName),
    (   Seasons == all_year
    ->  SeasonList = [all_year]
    ;   SeasonList = Seasons
    ),
    (   perishable(Product)
    ->  Perishable = true
    ;   Perishable = false
    ),
    findall(_{taste: Taste, intensity: Intensity},
            flavor(Product, Taste, Intensity),
            Flavors),
    Dict = _{ id: Product,
              name: Name,
              category: Category,
              category_name: CategoryName,
              shelf_life: ShelfLife,
              kcal: Kcal,
              seasons: SeasonList,
              perishable: Perishable,
              flavors: Flavors }.

% recipe_full(+Рецепт, -Словарь) - полное описание рецепта.
recipe_full(Recipe, Dict) :-
    recipe(Recipe, Name, Cuisine, Time, Difficulty, Portions, Class),
    time_class(Recipe, TimeClass),
    time_class_range(TimeClass, TimeClassName, _, _),
    difficulty_label(Difficulty, DifficultyName),
    recipe_kcal_per_portion(Recipe, Kcal),
    findall(_{product: Product,
              product_name: ProductName,
              qty: Qty,
              unit: Unit,
              unit_name: UnitName,
              role: Role,
              role_name: RoleName},
            ( ingredient(Recipe, Product, Qty, Unit, Role),
              product_name(Product, ProductName),
              unit_label(Unit, UnitName),
              role_label(Role, RoleName) ),
            Ingredients),
    findall(_{n: N, text: Text, equipment: Eq, equipment_name: EqName},
            ( step(Recipe, N, Text, Eq),
              equipment_name(Eq, EqName) ),
            Steps0),
    sort_steps(Steps0, Steps),
    recipe_equipment(Recipe, EquipmentIds),
    equipment_refs(EquipmentIds, Equipment),
    findall(DietId,
            ( diet(DietId, _, _), recipe_suits_diet(Recipe, DietId) ),
            SuitableDiets),
    Dict = _{ id: Recipe,
              name: Name,
              cuisine: Cuisine,
              time: Time,
              time_class: TimeClass,
              time_class_name: TimeClassName,
              difficulty: Difficulty,
              difficulty_name: DifficultyName,
              portions: Portions,
              dish_class: Class,
              kcal: Kcal,
              ingredients: Ingredients,
              steps: Steps,
              equipment: Equipment,
              suitable_diets: SuitableDiets }.

sort_steps(Steps0, Steps) :-
    map_list_to_pairs(step_number, Steps0, Pairs),
    keysort(Pairs, Sorted),
    pairs_values(Sorted, Steps).

step_number(Dict, N) :-
    get_dict(n, Dict, N).

% sub_dict(+ТермЗамены, -Словарь)
sub_dict(sub(From, To, Ratio, Quality), Dict) :-
    product_name(From, FromName),
    product_name(To, ToName),
    quality_label(Quality, QualityName),
    Dict = _{ from: From,
              from_name: FromName,
              to: To,
              to_name: ToName,
              ratio: Ratio,
              quality: Quality,
              quality_name: QualityName }.

% conflict_dict(+ТермКонфликта, -Словарь)
conflict_dict(conflict(A, B, Reason), Dict) :-
    product_name(A, AName),
    product_name(B, BName),
    Dict = _{ first: A, first_name: AName,
              second: B, second_name: BName,
              reason: Reason }.

menu_conflict_dict(menu_conflict(R1, R2, A, B, Reason), Dict) :-
    recipe_name(R1, R1Name),
    recipe_name(R2, R2Name),
    product_name(A, AName),
    product_name(B, BName),
    Dict = _{ first_recipe: R1, first_recipe_name: R1Name,
              second_recipe: R2, second_recipe_name: R2Name,
              first_product: A, first_product_name: AName,
              second_product: B, second_product_name: BName,
              reason: Reason }.

% diagnosis_dict(+Диагноз, -Словарь)
diagnosis_dict(balanced, _{kind: balanced, taste: null, text: 'вкус сбалансирован'}) :- !.
diagnosis_dict(flat, _{kind: flat, taste: null, text: 'вкусовая палитра бедная'}) :- !.
diagnosis_dict(dominated(Taste), Dict) :-
    !,
    taste_label(Taste, TasteName),
    format(atom(Text), 'доминирует ~w вкус', [TasteName]),
    Dict = _{kind: dominated, taste: Taste, text: Text}.
diagnosis_dict(Other, _{kind: Other, taste: null, text: ''}).

% card_dict(+Рецепт, -Словарь) - карточка рекомендации.
card_dict(Recipe, Dict) :-
    recommendation_card(Recipe,
                        card(_, Name, Cuisine, Time, TimeClass, Difficulty,
                             Portions, Kcal, Score,
                             components(Cov, Flav, Seas, TimeF, SkillF, Penalty),
                             Plan, MissingSpices, OutOfSeason,
                             Diagnosis, Conflicts)),
    time_class_range(TimeClass, TimeClassName, _, _),
    difficulty_label(Difficulty, DifficultyName),
    maplist(sub_dict, Plan, Subs),
    product_refs(MissingSpices, Spices),
    product_refs(OutOfSeason, OutSeason),
    diagnosis_dict(Diagnosis, DiagnosisDict),
    maplist(conflict_dict, Conflicts, ConflictDicts),
    explain_recommendation(Recipe, ExplainLines),
    Dict = _{ id: Recipe,
              name: Name,
              cuisine: Cuisine,
              time: Time,
              time_class: TimeClass,
              time_class_name: TimeClassName,
              difficulty: Difficulty,
              difficulty_name: DifficultyName,
              portions: Portions,
              kcal: Kcal,
              score: Score,
              components: _{ coverage: Cov,
                             flavor: Flav,
                             seasonal: Seas,
                             time: TimeF,
                             skill: SkillF,
                             penalty: Penalty },
              substitutions: Subs,
              missing_spices: Spices,
              out_of_season: OutSeason,
              flavor_diagnosis: DiagnosisDict,
              conflicts: ConflictDicts,
              explanation: ExplainLines }.

% =====================================================================
% ЗАПРОСЫ
% =====================================================================

% --- Статистика базы знаний ---
api_result(statistics, Dict) :-
    kb_statistics(Stats),
    dict_create(StatsDict, stats, Stats),
    Dict = _{ok: true, statistics: StatsDict}.

% --- Справочники для интерфейса ---
api_result(catalog, Dict) :-
    findall(P, product_full(_, P), Products),
    findall(R, recipe_short(_, R), Recipes),
    findall(_{id: D, name: N, description: Descr},
            diet(D, N, Descr),
            Diets),
    findall(_{id: A, name: N}, allergen(A, N), Allergens),
    findall(_{id: E, name: N, kind: K}, equipment(E, N, K), Equipment),
    findall(_{id: C, name: N, parent: Parent},
            category(C, N, Parent),
            Categories),
    findall(_{id: S, name: N, rank: Rank}, skill_rank(S, N, Rank), Skills),
    findall(_{id: T, name: N, from: From, to: To},
            time_class_range(T, N, From, To),
            TimeClasses),
    Dict = _{ ok: true,
              products: Products,
              recipes: Recipes,
              diets: Diets,
              allergens: Allergens,
              equipment: Equipment,
              categories: Categories,
              skills: Skills,
              time_classes: TimeClasses }.

recipe_short(Recipe, Dict) :-
    recipe(Recipe, Name, Cuisine, Time, Difficulty, Portions, Class),
    time_class(Recipe, TimeClass),
    recipe_kcal_per_portion(Recipe, Kcal),
    Dict = _{ id: Recipe, name: Name, cuisine: Cuisine, time: Time,
              time_class: TimeClass, difficulty: Difficulty,
              portions: Portions, dish_class: Class, kcal: Kcal }.

% --- Текущий профиль пользователя ---
api_result(profile, Dict) :-
    profile_summary(profile(Products, Equipment, Diets, Allergens,
                            Skill, TimeLimit, Portions)),
    findall(_{id: P, name: N, qty: Qty},
            ( member(P-Qty, Products), product_name(P, N) ),
            ProductDicts),
    equipment_refs(Equipment, EquipmentDicts),
    findall(_{id: D, name: N}, ( member(D, Diets), diet(D, N, _) ), DietDicts),
    findall(_{id: A, name: N}, ( member(A, Allergens), allergen(A, N) ), AllergenDicts),
    skill_rank(Skill, SkillName, _),
    findall(_{id: P2, name: N2},
            ( user_disliked(P2), product_name(P2, N2) ),
            Disliked),
    current_season(Season),
    season_name(Season, SeasonName),
    Dict = _{ ok: true,
              products: ProductDicts,
              equipment: EquipmentDicts,
              diets: DietDicts,
              allergens: AllergenDicts,
              skill: Skill,
              skill_name: SkillName,
              time_limit: TimeLimit,
              portions: Portions,
              disliked: Disliked,
              season: Season,
              season_name: SeasonName }.

% --- Рейтинг рекомендаций ---
api_result(recommendations(N), Dict) :-
    top_recommendations(N, Top),
    findall(Card,
            ( member(_-Recipe, Top), card_dict(Recipe, Card) ),
            Cards),
    length(Cards, Count),
    Dict = _{ok: true, count: Count, recommendations: Cards}.

% --- Полный разбор всех рецептов по статусу ---
% Запрос возвращает КАЖДЫЙ рецепт базы знаний с его статусом.
% Это нужно интерфейсу, чтобы показать не только то, что доступно,
% но и то, что недоступно, и по какой причине: система, молча
% скрывающая часть базы знаний, выглядит для пользователя
% непредсказуемой.
api_result(survey, Dict) :-
    findall(Entry, recipe_status(_, Entry), Entries),
    Dict = _{ok: true, recipes: Entries}.

recipe_status(Recipe, Dict) :-
    recipe(Recipe, Name, _, _, _, _, _),
    (   can_cook(Recipe)
    ->  Status = available,
        StatusText = 'можно приготовить',
        Reason = null,
        Missing = []
    ;   can_cook_with_substitutions(Recipe, _)
    ->  Status = with_substitution,
        StatusText = 'можно приготовить с заменой продуктов',
        Reason = null,
        Missing = []
    ;   nearly_cookable(Recipe, MissingIds, _)
    ->  Status = nearly,
        StatusText = 'не хватает немного продуктов',
        Reason = null,
        product_refs(MissingIds, Missing)
    ;   Status = rejected,
        StatusText = 'недоступно',
        (   rejection_reason(Recipe, ReasonTerm),
            reason_text(ReasonTerm, Reason)
        ->  true
        ;   Reason = 'причина не определена'
        ),
        Missing = []
    ),
    recipe_score(Recipe, Score, _),
    Dict = _{ id: Recipe, name: Name, status: Status,
              status_text: StatusText, reason: Reason,
              missing: Missing, score: Score }.

% --- Карточка одного рецепта ---
api_result(card(Recipe), Dict) :-
    (   recipe(Recipe, _, _, _, _, _, _)
    ->  recipe_full(Recipe, Full),
        card_dict(Recipe, Card),
        Dict = _{ok: true, recipe: Full, card: Card}
    ;   Dict = _{ok: false, error: 'рецепт с таким идентификатором не найден'}
    ).

% --- Полное описание рецепта без оценок ---
api_result(recipe(Recipe), Dict) :-
    (   recipe_full(Recipe, Full)
    ->  Dict = _{ok: true, recipe: Full}
    ;   Dict = _{ok: false, error: 'рецепт с таким идентификатором не найден'}
    ).

% --- Объяснение рекомендации ---
api_result(explain(Recipe), Dict) :-
    (   recipe(Recipe, Name, _, _, _, _, _)
    ->  explain_recommendation(Recipe, Lines),
        Dict = _{ok: true, id: Recipe, name: Name, lines: Lines}
    ;   Dict = _{ok: false, error: 'рецепт с таким идентификатором не найден'}
    ).

% --- Объяснение отказа ---
api_result(rejection(Recipe), Dict) :-
    (   recipe(Recipe, Name, _, _, _, _, _)
    ->  explain_rejection(Recipe, Lines),
        findall(_{term: TermText, text: Text},
                ( rejected(Recipe, Reason),
                  reason_text(Reason, Text),
                  format(atom(TermText), '~p', [Reason]) ),
                Reasons),
        Dict = _{ok: true, id: Recipe, name: Name, lines: Lines, reasons: Reasons}
    ;   Dict = _{ok: false, error: 'рецепт с таким идентификатором не найден'}
    ).

% --- Дерево доказательства (метаинтерпретатор) ---
api_result(proof(Recipe), Dict) :-
    (   recipe(Recipe, Name, _, _, _, _, _)
    ->  (   solve(can_cook(Recipe), Proof)
        ->  proof_lines(Proof, Lines),
            proof_depth(Proof, Depth),
            proof_size(Proof, Size),
            Proved = true
        ;   Lines = ['Цель can_cook недоказуема для этого блюда при текущем профиле.'],
            Depth = 0,
            Size = 0,
            Proved = false
        ),
        Dict = _{ok: true, id: Recipe, name: Name, proved: Proved,
                 lines: Lines, depth: Depth, size: Size}
    ;   Dict = _{ok: false, error: 'рецепт с таким идентификатором не найден'}
    ).

% --- Масштабирование рецепта ---
api_result(scale(Recipe, Portions), Dict) :-
    (   recipe(Recipe, Name, _, _, _, BasePortions, _),
        integer(Portions),
        Portions > 0
    ->  scale_recipe(Recipe, Portions, Items),
        findall(_{product: P, product_name: PName, qty: Qty,
                  unit: Unit, unit_name: UnitName,
                  role: Role, role_name: RoleName},
                ( member(item(P, Qty, Unit, Role), Items),
                  product_name(P, PName),
                  unit_label(Unit, UnitName),
                  role_label(Role, RoleName) ),
                ItemDicts),
        Factor is Portions / BasePortions,
        Dict = _{ok: true, id: Recipe, name: Name,
                 base_portions: BasePortions, portions: Portions,
                 factor: Factor, items: ItemDicts}
    ;   Dict = _{ok: false, error: 'некорректный рецепт или число порций'}
    ).

% --- Список покупок ---
api_result(shopping(Recipe, Portions), Dict) :-
    (   recipe(Recipe, Name, _, _, _, _, _),
        integer(Portions),
        Portions > 0
    ->  shopping_list(Recipe, Portions, List),
        findall(_{product: P, product_name: PName, qty: Qty,
                  unit: Unit, unit_name: UnitName},
                ( member(buy(P, Qty, Unit), List),
                  product_name(P, PName),
                  unit_label(Unit, UnitName) ),
                Items),
        explain_shopping(Recipe, Portions, Lines),
        Dict = _{ok: true, id: Recipe, name: Name,
                 portions: Portions, items: Items, lines: Lines}
    ;   Dict = _{ok: false, error: 'некорректный рецепт или число порций'}
    ).

% --- Прямой вывод ---
api_result(forward, Dict) :-
    forward_chain(Cycles, FactCount),
    fc_report(Report),
    fc_trace(Trace),
    findall(_{cycle: Cycle, rule: Rule, rule_text: RuleText, fact: FactText},
            ( member(step(Cycle, Rule, Fact), Trace),
              production(Rule, RuleText, _, _),
              fact_text(Fact, FactText) ),
            TraceDicts),
    findall(_{id: Id, text: Text}, production(Id, Text, _, _), Productions),
    Dict = _{ok: true, cycles: Cycles, fact_count: FactCount,
             report: Report, trace: TraceDicts, productions: Productions}.

% --- Объяснение выведенного факта прямого вывода ---
api_result(fc_why(FactText), Dict) :-
    (   term_to_atom(Fact, FactText),
        wm(Fact)
    ->  fc_why(Fact, Lines),
        Dict = _{ok: true, lines: Lines}
    ;   Dict = _{ok: false, error: 'факт в рабочей памяти не найден'}
    ).

% --- Фреймовое описание объекта ---
api_result(frame(Instance), Dict) :-
    (   describe_instance(Instance, Description)
    ->  findall(_{slot: Slot, value: ValueText, origin: OriginKind,
                  origin_text: OriginText},
                ( member(slot(Slot, Value, Origin), Description),
                  value_text(Value, ValueText),
                  origin_kind(Origin, OriginKind),
                  origin_label(Origin, OriginText) ),
                Slots),
        instance_of(Instance, Frame),
        frame_ancestor_chain(Frame, Chain),
        Dict = _{ok: true, instance: Instance, frame: Frame,
                 ancestors: Chain, slots: Slots}
    ;   Dict = _{ok: false, error: 'объект не является экземпляром фрейма'}
    ).

value_text(Value, Text) :-
    (   atom(Value)
    ->  Text = Value
    ;   number(Value)
    ->  Text = Value
    ;   format(atom(Text), '~p', [Value])
    ).

origin_kind(override,        override)  :- !.
origin_kind(inherited(_),    inherited) :- !.
origin_kind(default(_),      default)   :- !.
origin_kind(computed(_, _),  computed)  :- !.
origin_kind(_,               unknown).

frame_ancestor_chain(Frame, Chain) :-
    findall(Ancestor, frame_ancestor(Frame, Ancestor), Chain).

% --- Иерархия фреймов ---
api_result(frames, Dict) :-
    findall(_{frame: F, parent: P}, frame(F, P), Frames),
    findall(_{instance: I, frame: F},
            ( recipe(I, _, _, _, _, _, _), instance_of(I, F) ),
            Instances),
    Dict = _{ok: true, frames: Frames, instances: Instances}.

% --- Проверка совместимости меню ---
api_result(menu(Recipes), Dict) :-
    (   is_list(Recipes),
        forall(member(R, Recipes), recipe(R, _, _, _, _, _, _))
    ->  menu_conflicts(Recipes, Conflicts),
        maplist(menu_conflict_dict, Conflicts, ConflictDicts),
        findall(Ref, ( member(R, Recipes), recipe_ref(R, Ref) ), Refs),
        aggregate_all(sum(Kcal),
                      ( member(R, Recipes), recipe_kcal_per_portion(R, Kcal) ),
                      TotalKcal),
        length(Conflicts, ConflictCount),
        (   ConflictCount =:= 0
        ->  Verdict = 'меню совместимо'
        ;   Verdict = 'в меню есть конфликты совместимости'
        ),
        Dict = _{ok: true, recipes: Refs, conflicts: ConflictDicts,
                 conflict_count: ConflictCount, total_kcal: TotalKcal,
                 verdict: Verdict}
    ;   Dict = _{ok: false, error: 'в списке есть неизвестный рецепт'}
    ).

% --- Семантическая сеть ---
% Возвращает граф знаний в виде узлов и дуг. Типы дуг соответствуют
% отношениям предметной области: is_a (иерархия категорий),
% belongs_to (продукт - категория), has_ingredient (рецепт - продукт),
% requires (рецепт - инвентарь), forbids (диета - категория),
% substitutes (замена), incompatible_with (несовместимость).
api_result(semantic_net, Dict) :-
    findall(_{id: Id, label: Label, type: Type}, net_node(Id, Label, Type), Nodes),
    findall(_{from: From, to: To, type: Type, label: Label},
            net_edge(From, To, Type, Label),
            Edges),
    length(Nodes, NodeCount),
    length(Edges, EdgeCount),
    Dict = _{ok: true, nodes: Nodes, edges: Edges,
             node_count: NodeCount, edge_count: EdgeCount}.

net_node(Id, Label, category) :-
    category(Id, Label, _).
net_node(Id, Label, product) :-
    product(Id, Label, _, _, _, _).
net_node(Id, Label, recipe) :-
    recipe(Id, Label, _, _, _, _, _).
net_node(Id, Label, equipment) :-
    equipment(Id, Label, _).
net_node(Id, Label, diet) :-
    diet(Id, Label, _).

net_edge(Sub, Super, is_a, 'является разновидностью') :-
    category(Sub, _, Super),
    Super \== root.
net_edge(Product, Category, belongs_to, 'относится к категории') :-
    product(Product, _, Category, _, _, _).
net_edge(Recipe, Product, has_ingredient, Label) :-
    ingredient(Recipe, Product, _, _, Role),
    role_label(Role, Label).
% Рецепт связывается ДО обращения к recipe_equipment/2. Предикат
% построен на setof_or_empty/3, внутри которого стоит условная
% конструкция, а она отсекает альтернативы: при несвязанном первом
% аргументе вернулся бы инвентарь только одного рецепта.
net_edge(Recipe, Equipment, requires, 'требует инвентарь') :-
    recipe(Recipe, _, _, _, _, _, _),
    recipe_equipment(Recipe, List),
    member(Equipment, List).
net_edge(Diet, Category, forbids, 'запрещает категорию') :-
    diet_forbids_category(Diet, Category).
net_edge(Diet, Product, forbids_product, 'запрещает продукт') :-
    diet_forbids_product(Diet, Product).
net_edge(From, To, substitutes, Label) :-
    substitute(From, To, _, _, Quality),
    quality_label(Quality, Label).
net_edge(A, B, incompatible_with, Reason) :-
    incompatible(A, B, Reason).

% --- Данные для построения онтологии OWL ---
% Prolog отдает содержимое базы знаний в нейтральной форме, а
% построение OWL-файла выполняет Python-модуль через Owlready2.
% Разделение сделано сознательно: формат OWL - это задача слоя
% интеграции, а не логического ядра.
api_result(ontology, Dict) :-
    findall(_{id: C, name: N, parent: P}, category(C, N, P), Categories),
    findall(_{id: P, name: N, category: C, shelf_life: S, kcal: K},
            product(P, N, C, S, K, _),
            Products),
    findall(_{id: R, name: N, cuisine: Cu, time: T, difficulty: D,
              portions: Po, dish_class: Cl},
            recipe(R, N, Cu, T, D, Po, Cl),
            Recipes),
    findall(_{recipe: R2, product: P2, role: Role},
            ingredient(R2, P2, _, _, Role),
            Ingredients),
    findall(_{id: D2, name: N2, forbids_categories: Cats, forbids_products: Prods},
            ( diet(D2, N2, _),
              findall(C2, diet_forbids_category(D2, C2), Cats),
              findall(P3, diet_forbids_product(D2, P3), Prods) ),
            Diets),
    findall(_{id: E, name: N3}, equipment(E, N3, _), Equipment),
    findall(_{recipe: R3, equipment: E2},
            ( recipe(R3, _, _, _, _, _, _),
              recipe_equipment(R3, List),
              member(E2, List) ),
            RecipeEquipment),
    Dict = _{ ok: true,
              categories: Categories,
              products: Products,
              recipes: Recipes,
              ingredients: Ingredients,
              diets: Diets,
              equipment: Equipment,
              recipe_equipment: RecipeEquipment }.

% --- Выгрузка обучающих признаков для модуля машинного обучения ---
% Признаки рецепта, не зависящие от профиля пользователя: по ним
% Python-модуль генерирует обучающую выборку и обучает модель.
api_result(features, Dict) :-
    findall(Features, recipe_features(_, Features), List),
    Dict = _{ok: true, features: List}.

recipe_features(Recipe, Dict) :-
    recipe(Recipe, Name, Cuisine, Time, Difficulty, Portions, Class),
    difficulty_rank(Difficulty, DifficultyRank),
    recipe_kcal_per_portion(Recipe, Kcal),
    flavor_balance(Recipe, FlavorScore, _),
    aggregate_all(count, ingredient(Recipe, _, _, _, _), IngredientCount),
    aggregate_all(count, ingredient(Recipe, _, _, _, key), KeyCount),
    aggregate_all(count, step(Recipe, _, _, _), StepCount),
    recipe_equipment(Recipe, EquipmentList),
    length(EquipmentList, EquipmentCount),
    findall(Taste-Intensity, recipe_taste(Recipe, Taste, Intensity), Tastes),
    dict_create(TasteDict, tastes, Tastes),
    findall(Season-Score, season_score_pair(Recipe, Season, Score), Seasons),
    dict_create(SeasonDict, seasons, Seasons),
    Dict = _{ id: Recipe,
              name: Name,
              cuisine: Cuisine,
              dish_class: Class,
              time: Time,
              difficulty_rank: DifficultyRank,
              portions: Portions,
              kcal: Kcal,
              flavor_balance: FlavorScore,
              ingredient_count: IngredientCount,
              key_ingredient_count: KeyCount,
              step_count: StepCount,
              equipment_count: EquipmentCount,
              tastes: TasteDict,
              seasonality: SeasonDict }.

% season_score_pair(+Рецепт, -Сезон, -Оценка)
% Сезонная оценка рецепта для каждого из четырех сезонов. Текущая
% установка сезона на время расчета подменяется и затем
% восстанавливается, чтобы запрос не имел побочного эффекта.
season_score_pair(Recipe, Season, Score) :-
    member(Season, [spring, summer, autumn, winter]),
    (   season_override(Saved)
    ->  Restore = set_season(Saved)
    ;   Restore = clear_season
    ),
    set_season(Season),
    seasonal_score(Recipe, Score),
    call(Restore).

% --- Проверка связи ---
api_result(ping, _{ok: true, system: 'Система рецептов и кулинарных рекомендаций',
                   variant: 30, engine: swi_prolog}).

% --- Неизвестный запрос ---
api_result(Request, _{ok: false, error: Text}) :-
    format(atom(Text), 'неизвестный запрос API: ~p', [Request]).
