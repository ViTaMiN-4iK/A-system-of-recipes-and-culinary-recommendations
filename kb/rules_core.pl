% =====================================================================
% rules_core.pl
% Вариант 30. Система рецептов и кулинарных рекомендаций
%
% Назначение файла: ядро механизма обратного вывода. Здесь собраны
% правила, отвечающие на вопрос "можно ли приготовить это блюдо" -
% проверка жестких ограничений (аллергены, диета, инвентарь, время,
% навык) и проверка наличия ингредиентов в кладовой пользователя.
%
% Все правила этого файла детерминированы по смыслу: предикат либо
% доказывается, либо нет. Количественные оценки рецептов вынесены
% в rules_advanced.pl, продукционный прямой вывод - в forward.pl.
% =====================================================================
:- encoding(utf8).

% =====================================================================
% 0. СЛУЖЕБНЫЙ ПРЕДИКАТ СБОРА РЕШЕНИЙ
% =====================================================================

% setof_or_empty(+Шаблон, +Цель, -Список)
% setof/3, возвращающий пустой список вместо неудачи, когда решений нет.
%
% Внимание на порядок унификации. Прямолинейная запись
%     ( setof(T, G, Out) -> true ; Out = [] )
% содержит дефект, который не проявляется при вызове со свободной
% переменной и ломает логику при вызове со связанной. Если Out уже
% связан - например, проверяется условие missing_equipment(R, []) -
% то setof/3 попытается унифицировать найденный непустой список
% с [], потерпит неудачу, и управление уйдет в ветку Out = [],
% которая успешно сработает. Предикат вернет "ничего не найдено"
% ровно в том случае, когда на самом деле что-то найдено.
%
% Поэтому результат setof/3 собирается в СВЕЖУЮ переменную Found
% и только затем унифицируется с выходным аргументом.
setof_or_empty(Template, Goal, List) :-
    (   setof(Template, Goal, Found)
    ->  List = Found
    ;   List = []
    ).

% =====================================================================
% 1. РЕКУРСИВНЫЙ ОБХОД ИЕРАРХИИ КАТЕГОРИЙ
% =====================================================================

% is_subcategory(?Подкатегория, ?Надкатегория)
% Транзитивное замыкание отношения "категория - родительская категория".
% Отношение рефлексивно: каждая категория является своей подкатегорией,
% это упрощает запись правил, которым безразлично, задан запрет на
% конкретной категории или на одном из ее предков.
%
% Рекурсия завершается, потому что цепочка родителей конечна и
% оканчивается служебной вершиной root, для которой факта category/3
% не существует.
is_subcategory(Cat, Cat) :-
    category(Cat, _, _).
is_subcategory(Sub, Super) :-
    category(Sub, _, Parent),
    is_subcategory(Parent, Super).

% category_path(+Категория, -Путь)
% Путь от категории до корня иерархии в виде списка идентификаторов.
% Используется модулем визуализации семантической сети и выводом
% объяснений ("свекла - корнеплод - овощ - продукты питания").
category_path(root, [root]) :- !.
category_path(Cat, [Cat | Rest]) :-
    category(Cat, _, Parent),
    category_path(Parent, Rest).

% category_depth(+Категория, -Глубина)
category_depth(Cat, Depth) :-
    category_path(Cat, Path),
    length(Path, Depth).

% product_category(?Продукт, ?Категория)
% Продукт принадлежит категории, если категория совпадает с его
% собственной или является одним из ее предков.
product_category(Product, Category) :-
    product(Product, _, Own, _, _, _),
    is_subcategory(Own, Category).

% product_name(+Продукт, -Наименование), recipe_name(+Рецепт, -Наименование)
% Служебные проекции фактов: интерфейсному слою нужны только названия,
% и обращение к ним отдельным предикатом избавляет Python-код от
% знания арности фактов базы знаний.
product_name(Product, Name) :- product(Product, Name, _, _, _, _).
recipe_name(Recipe, Name)    :- recipe(Recipe, Name, _, _, _, _, _).
category_name(Cat, Name)     :- category(Cat, Name, _).
equipment_name(Eq, Name)     :- equipment(Eq, Name, _).
diet_name(Diet, Name)        :- diet(Diet, Name, _).

% perishable(+Продукт)
% Скоропортящийся продукт - срок хранения не превышает недели.
% Признак используется при формировании рекомендации "использовать
% в первую очередь".
perishable(Product) :-
    product(Product, _, _, ShelfLife, _, _),
    ShelfLife =< 7.

% =====================================================================
% 2. ДИЕТИЧЕСКИЕ ОГРАНИЧЕНИЯ
% =====================================================================

% diet_restriction(+Диета, ?Продукт, -Основание)
% Основание запрета: direct - прямой запрет продукта,
% category(К) - запрет унаследован от категории К.
% Предикат нужен модулю объяснений, чтобы сообщить пользователю
% не только факт запрета, но и его причину.
diet_restriction(Diet, Product, direct) :-
    diet_forbids_product(Diet, Product).
diet_restriction(Diet, Product, category(Cat)) :-
    diet_forbids_category(Diet, Cat),
    product_category(Product, Cat).

% forbidden_for_diet(?Продукт, +Диета)
% Продукт запрещен диетой, если для него есть основание запрета
% И нет явного разрешения. Отрицание по неудаче перед проверкой
% запрета реализует приоритет исключения над общим правилом -
% это немонотонная составляющая вывода: добавление факта
% diet_allows_product/2 ОТМЕНЯЕТ ранее выводимое заключение.
forbidden_for_diet(Product, Diet) :-
    \+ diet_allows_product(Diet, Product),
    diet_restriction(Diet, Product, _).

% diet_blocker(+Рецепт, +Диета, -Продукт)
% Продукт рецепта, из-за которого рецепт несовместим с диетой.
% Необязательные ингредиенты (роль optional) блокирующими не считаются:
% их можно просто не добавлять, о чем система сообщает отдельно.
diet_blocker(Recipe, Diet, Product) :-
    ingredient(Recipe, Product, _, _, Role),
    Role \== optional,
    forbidden_for_diet(Product, Diet).

% diet_droppable(+Рецепт, +Диета, -Продукт)
% Необязательный ингредиент, который следует исключить ради диеты.
diet_droppable(Recipe, Diet, Product) :-
    ingredient(Recipe, Product, _, _, optional),
    forbidden_for_diet(Product, Diet).

% recipe_kcal_per_portion(+Рецепт, -Ккал)
% Калорийность одной порции. Специи и приправы в расчет не входят:
% их вклад в энергетическую ценность пренебрежимо мал по сравнению
% с погрешностью самих табличных данных.
recipe_kcal_per_portion(Recipe, Kcal) :-
    recipe(Recipe, _, _, _, _, Portions, _),
    findall(K,
            ( ingredient(Recipe, Product, Qty, Unit, _),
              ingredient_kcal(Product, Qty, Unit, K) ),
            List),
    sum_list(List, Total),
    Kcal is round(Total / Portions).

ingredient_kcal(Product, Qty, Unit, Kcal) :-
    product(Product, _, _, _, Per100, _),
    unit_grams(Product, Qty, Unit, Grams),
    Kcal is Grams * Per100 / 100.

% unit_grams(+Продукт, +Количество, +Единица, -Граммы)
% Приведение количества к граммам. Отсечение в каждом предложении
% делает предикат детерминированным - это обязательно, иначе
% findall/3 в расчете калорийности учел бы один ингредиент дважды.
unit_grams(_, Qty, g,  Qty)  :- !.
unit_grams(_, Qty, ml, Qty)  :- !.
unit_grams(Product, Qty, pc, Grams) :-
    !,
    piece_weight(Product, W),
    Grams is Qty * W.
unit_grams(_, _, tsp,  0) :- !.
unit_grams(_, _, tbsp, 0) :- !.

piece_weight(egg,      60) :- !.
piece_weight(banana,  120) :- !.
piece_weight(bay_leaf,  0) :- !.
piece_weight(_,        50).

% kcal_limit_ok(+Рецепт, +Диета)
% Если у диеты есть ограничение калорийности, оно проверяется;
% если ограничения нет, условие считается выполненным.
kcal_limit_ok(Recipe, Diet) :-
    (   diet_kcal_limit(Diet, Max)
    ->  recipe_kcal_per_portion(Recipe, Kcal),
        Kcal =< Max
    ;   true
    ).

% recipe_suits_diet(?Рецепт, +Диета)
% Рецепт совместим с диетой: нет блокирующих ингредиентов и
% соблюден лимит калорийности.
recipe_suits_diet(Recipe, Diet) :-
    recipe(Recipe, _, _, _, _, _, _),
    \+ diet_blocker(Recipe, Diet, _),
    kcal_limit_ok(Recipe, Diet).

% diets_ok(+Рецепт)
% Рецепт совместим со ВСЕМИ диетами, объявленными в профиле.
% При пустом списке диет forall/2 истинно, и ограничение не действует.
diets_ok(Recipe) :-
    forall(user_diet(Diet), recipe_suits_diet(Recipe, Diet)).

% =====================================================================
% 3. АЛЛЕРГЕНЫ
% =====================================================================

% recipe_allergen(?Рецепт, ?Аллерген, -Продукт)
recipe_allergen(Recipe, Allergen, Product) :-
    ingredient(Recipe, Product, _, _, Role),
    Role \== optional,
    allergen_product(Allergen, Product).

% allergen_safe(+Рецепт)
% Жесткое ограничение: рецепт, содержащий аллерген пользователя
% в обязательном ингредиенте, исключается безусловно. Замена
% аллергенного продукта не предлагается - цена ошибки здесь
% несопоставима с удобством подбора.
allergen_safe(Recipe) :-
    \+ ( user_allergen(Allergen),
         recipe_allergen(Recipe, Allergen, _) ).

% =====================================================================
% 4. КУХОННЫЙ ИНВЕНТАРЬ
% =====================================================================

% recipe_equipment(+Рецепт, -Список)
% Потребность в инвентаре НЕ хранится отдельными фактами, а выводится
% из технологических шагов. Это исключает рассогласование между
% шагами рецепта и перечнем требуемого оборудования.
recipe_equipment(Recipe, List) :-
    setof_or_empty(Eq, N^Text^step(Recipe, N, Text, Eq), List).

% missing_equipment(+Рецепт, -Список)
missing_equipment(Recipe, Missing) :-
    setof_or_empty(Eq,
                   N^Text^( step(Recipe, N, Text, Eq),
                            \+ has_equipment(Eq) ),
                   Missing).

equipment_ok(Recipe) :-
    missing_equipment(Recipe, []).

% =====================================================================
% 5. ВРЕМЯ ПРИГОТОВЛЕНИЯ И УРОВЕНЬ НАВЫКА
% =====================================================================

% time_class(+Рецепт, -Класс)
% Формализация понятия "время приготовления" из задания варианта:
% непрерывная величина отображается в три качественные градации.
time_class(Recipe, Class) :-
    recipe(Recipe, _, _, Time, _, _, _),
    time_class_range(Class, _, Min, Max),
    Time >= Min,
    Time =< Max.

time_fits(Recipe) :-
    recipe(Recipe, _, _, Time, _, _, _),
    (   user_time_limit(Limit)
    ->  Time =< Limit
    ;   true
    ).

% skill_sufficient(+Рецепт)
% Навыка достаточно, если ранг сложности рецепта не превышает
% ранга навыка пользователя.
skill_sufficient(Recipe) :-
    recipe(Recipe, _, _, _, Difficulty, _, _),
    difficulty_rank(Difficulty, DiffRank),
    (   user_skill(Skill)
    ->  skill_rank(Skill, _, SkillRank)
    ;   SkillRank = 3
    ),
    DiffRank =< SkillRank.

% =====================================================================
% 6. НАЛИЧИЕ ИНГРЕДИЕНТОВ И ЗАМЕНЫ
% =====================================================================

% dish_context(+КлассБлюда, ?КонтекстЗамены)
% Сопоставление класса блюда и контекстов, в которых допустимы
% замены продуктов из таблицы substitute/5.
dish_context(soup,      soup).
dish_context(soup,      sauce).
dish_context(salad,     salad).
dish_context(main,      frying).
dish_context(main,      sauce).
dish_context(main,      soup).
dish_context(side,      frying).
dish_context(breakfast, frying).
dish_context(baking,    baking).
dish_context(drink,     salad).

% context_allowed(+Рецепт, +КонтекстИзТаблицыЗамен)
context_allowed(_, any) :- !.
context_allowed(Recipe, Context) :-
    recipe(Recipe, _, _, _, _, _, Class),
    dish_context(Class, Context).

% substitution_for(+Рецепт, +Продукт, -Заменитель, -Коэффициент, -Качество)
% Замена допустима, если:
%   1) исходного продукта в кладовой нет;
%   2) заменитель в кладовой есть;
%   3) контекст замены соответствует классу блюда;
%   4) заменитель не нарушает ни одну диету профиля;
%   5) заменитель не содержит аллергенов пользователя;
%   6) заменитель не входит в список нелюбимых продуктов;
%   7) заменитель не конфликтует по совместимости с остальными
%      ингредиентами рецепта (правило substitution_safe/3
%      определено в rules_advanced.pl).
% Условия 4-6 принципиальны: без них система предложила бы веганцу
% заменить растительное масло сливочным, то есть обошла бы
% собственное жесткое ограничение через механизм замен.
substitution_for(Recipe, Product, Sub, Ratio, Quality) :-
    ingredient(Recipe, Product, _, _, _),
    \+ has_product(Product, _),
    substitute(Product, Sub, Ratio, Context, Quality),
    has_product(Sub, _),
    context_allowed(Recipe, Context),
    \+ ( user_diet(Diet), forbidden_for_diet(Sub, Diet) ),
    \+ ( user_allergen(Allergen), allergen_product(Allergen, Sub) ),
    \+ user_disliked(Sub),
    substitution_safe(Recipe, Product, Sub).

% quality_rank(?Качество, ?Ранг) - порядок предпочтения замен.
quality_rank(full,      4).
quality_rank(good,      3).
quality_rank(acceptable,2).
quality_rank(emergency, 1).

% best_substitution(+Рецепт, +Продукт, -Заменитель, -Коэффициент, -Качество)
% Из всех допустимых замен выбирается замена наибольшего качества.
% Сортировка по убыванию ключа и взятие головы списка дает
% детерминированный результат даже при равных рангах.
best_substitution(Recipe, Product, Sub, Ratio, Quality) :-
    findall(Rank-s(S, R, Q),
            ( substitution_for(Recipe, Product, S, R, Q),
              quality_rank(Q, Rank) ),
            Candidates),
    Candidates \== [],
    sort(0, @>=, Candidates, [_-s(Sub, Ratio, Quality) | _]).

% substitution_plan(+Рецепт, -План)
% План замен для рецепта: список элементов sub(Исходный, Заменитель,
% Коэффициент, Качество) - по одной лучшей замене на каждый
% отсутствующий продукт.
substitution_plan(Recipe, Plan) :-
    findall(sub(Product, Sub, Ratio, Quality),
            ( ingredient(Recipe, Product, _, _, Role),
              Role \== optional,
              \+ has_product(Product, _),
              best_substitution(Recipe, Product, Sub, Ratio, Quality) ),
            Plan0),
    sort(Plan0, Plan).

% missing_key_ingredients(+Рецепт, -Список)
% Ключевые ингредиенты, которых нет в кладовой и для которых
% не нашлось допустимой замены. Пустой список означает, что блюдо
% в принципе может быть приготовлено.
missing_key_ingredients(Recipe, Missing) :-
    setof_or_empty(Product,
                   ( ingredient(Recipe, Product, _, _, key),
                     \+ has_product(Product, _),
                     \+ substitution_for(Recipe, Product, _, _, _) ),
                   Missing).

% missing_spices(+Рецепт, -Список)
% Отсутствующие специи выделены отдельно: их нехватка не препятствует
% приготовлению, но ухудшает результат, поэтому они попадают
% в рекомендации, а не в блокирующие условия.
missing_spices(Recipe, Missing) :-
    setof_or_empty(Product,
                   ( ingredient(Recipe, Product, _, _, spice),
                     \+ has_product(Product, _) ),
                   Missing).

% disliked_blocker(+Рецепт, -Продукт)
% Нелюбимый продукт блокирует рецепт только если он обязателен
% и не может быть заменен.
disliked_blocker(Recipe, Product) :-
    ingredient(Recipe, Product, _, _, Role),
    Role \== optional,
    user_disliked(Product),
    \+ substitution_for(Recipe, Product, _, _, _).

% =====================================================================
% 7. СВОДНЫЕ УСЛОВИЯ ВЫПОЛНИМОСТИ
% =====================================================================

% feasible(?Рецепт)
% Жесткие ограничения, не подлежащие компромиссу. Рецепт, не прошедший
% эту проверку, не попадает в выдачу ни при каком рейтинге - в том
% числе ни при какой оценке модели машинного обучения.
feasible(Recipe) :-
    recipe(Recipe, _, _, _, _, _, _),
    allergen_safe(Recipe),
    diets_ok(Recipe),
    time_fits(Recipe),
    skill_sufficient(Recipe),
    equipment_ok(Recipe),
    \+ disliked_blocker(Recipe, _).

% can_cook(?Рецепт)
% Строгий случай: все ключевые ингредиенты есть в кладовой,
% замены не требуются.
can_cook(Recipe) :-
    feasible(Recipe),
    forall(ingredient(Recipe, Product, _, _, key),
           has_product(Product, _)).

% can_cook_with_substitutions(?Рецепт, -План)
% Блюдо готовится, но часть продуктов придется заменить.
can_cook_with_substitutions(Recipe, Plan) :-
    feasible(Recipe),
    \+ can_cook(Recipe),
    missing_key_ingredients(Recipe, []),
    substitution_plan(Recipe, Plan),
    Plan \== [].

% nearly_cookable(?Рецепт, -Нехватка, -Количество)
% Почти доступные блюда: не хватает одного-двух ключевых продуктов.
% Такие рецепты показываются отдельным списком вместе со списком
% покупок - это полезнее, чем молча их отбросить.
nearly_cookable(Recipe, Missing, Count) :-
    feasible(Recipe),
    missing_key_ingredients(Recipe, Missing),
    length(Missing, Count),
    Count > 0,
    Count =< 2.

% rejected(?Рецепт, -Причина)
% Причина отклонения рецепта. Предикат перебирает жесткие ограничения
% в порядке убывания важности и возвращает первое нарушенное -
% пользователю нужна одна понятная причина, а не их полный перечень.
rejected(Recipe, allergen(Allergen, Product)) :-
    recipe(Recipe, _, _, _, _, _, _),
    user_allergen(Allergen),
    recipe_allergen(Recipe, Allergen, Product).
rejected(Recipe, diet(Diet, Product)) :-
    recipe(Recipe, _, _, _, _, _, _),
    user_diet(Diet),
    diet_blocker(Recipe, Diet, Product).
rejected(Recipe, diet_kcal(Diet, Kcal, Max)) :-
    recipe(Recipe, _, _, _, _, _, _),
    user_diet(Diet),
    diet_kcal_limit(Diet, Max),
    recipe_kcal_per_portion(Recipe, Kcal),
    Kcal > Max.
rejected(Recipe, time(Time, Limit)) :-
    recipe(Recipe, _, _, Time, _, _, _),
    user_time_limit(Limit),
    Time > Limit.
rejected(Recipe, skill(Difficulty, Skill)) :-
    recipe(Recipe, _, _, _, Difficulty, _, _),
    user_skill(Skill),
    \+ skill_sufficient(Recipe).
rejected(Recipe, equipment(Missing)) :-
    recipe(Recipe, _, _, _, _, _, _),
    missing_equipment(Recipe, Missing),
    Missing \== [].
rejected(Recipe, disliked(Product)) :-
    recipe(Recipe, _, _, _, _, _, _),
    disliked_blocker(Recipe, Product).
rejected(Recipe, ingredients(Missing)) :-
    recipe(Recipe, _, _, _, _, _, _),
    missing_key_ingredients(Recipe, Missing),
    Missing \== [].

% rejection_reason(+Рецепт, -Причина)
% Детерминированная версия: только первая найденная причина.
rejection_reason(Recipe, Reason) :-
    rejected(Recipe, Reason),
    !.
