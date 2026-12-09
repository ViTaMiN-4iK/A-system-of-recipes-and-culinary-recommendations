% =====================================================================
% test_kb.pl
% Вариант 30. Система рецептов и кулинарных рекомендаций
%
% Назначение файла: автоматические тесты базы знаний на штатном
% средстве SWI-Prolog - библиотеке plunit.
%
% Тесты проверяют не наличие отдельных фактов (это проверил бы любой
% просмотр файла), а именно РАБОТУ ПРАВИЛ ВЫВОДА: рекурсивный обход
% иерархии, приоритет исключений над запретами, невозможность обойти
% жесткое ограничение через механизм замен, достижение неподвижной
% точки прямым выводом, корректность нелинейного масштабирования.
%
% Каждый тест, зависящий от профиля пользователя, сам устанавливает
% нужный профиль в теле: порядок выполнения тестов в plunit не
% гарантирован, и опора на состояние, оставленное предыдущим тестом,
% дала бы тесты, проходящие или падающие в зависимости от порядка.
% Сезон фиксируется по той же причине.
%
% Запуск:
%   swipl -q -g run_tests -t halt kb/main.pl tests/test_kb.pl
% =====================================================================
:- encoding(utf8).

:- use_module(library(plunit)).

% Опция nondet у части тестов означает, что проверяемый предикат
% по смыслу недетерминирован и оставляет точку возврата: например
% products_conflict/3 доказуем двумя разными предложениями, а
% frame_ancestor/2 перечисляет предков. Без этой опции plunit
% сообщает о каждой такой проверке предупреждением, и настоящие
% замечания теряются в шуме.


% =====================================================================
:- begin_tests(hierarchy).
% =====================================================================

% Рефлексивность отношения "подкатегория".
test(subcategory_reflexive, [nondet]) :-
    is_subcategory(meat, meat).

% Транзитивность на три уровня: птица - мясо - животный белок.
test(subcategory_transitive, [nondet]) :-
    is_subcategory(poultry, animal_protein).

% Отношение не симметрично: животный белок не является подкатегорией птицы.
test(subcategory_not_symmetric, [fail]) :-
    is_subcategory(animal_protein, poultry).

% Продукт относится и к собственной категории, и ко всем ее предкам.
test(product_category_inherited, [nondet]) :-
    product_category(chicken, poultry),
    product_category(chicken, meat),
    product_category(chicken, animal_protein),
    product_category(chicken, food).

% Обход иерархии завершается: путь от листа до корня конечен.
test(category_path_terminates) :-
    category_path(poultry, Path),
    last(Path, root),
    length(Path, Length),
    Length >= 4.

% Скоропортящиеся продукты определяются по сроку хранения.
test(perishable) :-
    perishable(salmon),
    perishable(spinach),
    \+ perishable(rice),
    \+ perishable(salt).

:- end_tests(hierarchy).

% =====================================================================
:- begin_tests(diets).
% =====================================================================

% Запрет категории распространяется на все вложенные продукты:
% одного факта о запрете животного белка достаточно, чтобы закрыть
% и курицу (птица), и лосося (рыба), и яйцо.
test(vegan_forbids_by_category, [nondet]) :-
    reset_profile,
    forbidden_for_diet(chicken, vegan),
    forbidden_for_diet(salmon, vegan),
    forbidden_for_diet(egg, vegan),
    forbidden_for_diet(milk, vegan).

% Прямой запрет продукта работает там, где категория не помогает:
% мед относится к сладкому, но для веганской диеты запрещен.
test(vegan_forbids_honey_directly, [nondet]) :-
    reset_profile,
    forbidden_for_diet(honey, vegan),
    \+ forbidden_for_diet(sugar, vegan).

% ИСКЛЮЧЕНИЕ ПЕРЕКРЫВАЕТ ЗАПРЕТ: категория молочных продуктов
% запрещена безлактозной диетой, но для сливочного масла есть
% явное разрешение, и оно побеждает.
test(lactose_free_exception_wins, [nondet]) :-
    reset_profile,
    forbidden_for_diet(milk, lactose_free),
    forbidden_for_diet(cheese, lactose_free),
    \+ forbidden_for_diet(butter, lactose_free).

% Вегетарианская диета запрещает мясо, но не молоко и яйца.
test(vegetarian_allows_dairy, [nondet]) :-
    reset_profile,
    forbidden_for_diet(beef, vegetarian),
    \+ forbidden_for_diet(milk, vegetarian),
    \+ forbidden_for_diet(egg, vegetarian).

% Несовместимость рецепта с диетой выводится из состава.
test(borsch_not_vegan) :-
    reset_profile,
    \+ recipe_suits_diet(borsch, vegan).

test(ratatouille_is_vegan) :-
    reset_profile,
    recipe_suits_diet(ratatouille, vegan).

test(hummus_is_vegan_and_gluten_free) :-
    reset_profile,
    recipe_suits_diet(hummus, vegan),
    recipe_suits_diet(hummus, gluten_free).

% Безглютеновая диета отсекает макароны, но не безглютеновые крупы.
% Третья проверка показывает, зачем нужен прямой запрет продукта
% в дополнение к запрету категории: рис с овощами состоит из
% безглютеновых продуктов, но содержит соевый соус на пшеничной
% основе, и запрет категории его не отсекает.
test(gluten_free_filters_pasta) :-
    reset_profile,
    \+ recipe_suits_diet(pasta_pomodoro, gluten_free),
    \+ recipe_suits_diet(fried_rice_veg, gluten_free),
    recipe_suits_diet(buckwheat_mushroom, gluten_free).

% Необязательный ингредиент не блокирует рецепт: сметана в борще
% указана как optional, поэтому не делает борщ несовместимым
% с безлактозной диетой сама по себе.
test(optional_ingredient_not_blocking, [nondet]) :-
    reset_profile,
    \+ diet_blocker(borsch, lactose_free, sour_cream),
    diet_droppable(borsch, lactose_free, sour_cream).

% Ограничение калорийности проверяется отдельно от состава.
test(kcal_limit) :-
    reset_profile,
    recipe_kcal_per_portion(green_smoothie, Low),
    Low < 450,
    recipe_suits_diet(green_smoothie, low_calorie).

:- end_tests(diets).

% =====================================================================
:- begin_tests(allergens).
% =====================================================================

% Аллерген в обязательном ингредиенте делает рецепт небезопасным.
test(nuts_allergen_blocks) :-
    reset_profile,
    set_allergens([nuts]),
    \+ allergen_safe(spinach_cheese_salad),
    reset_profile.

% Аллергия на рыбу не влияет на блюда без рыбы.
test(fish_allergen_is_selective) :-
    reset_profile,
    set_allergens([fish_al]),
    \+ allergen_safe(baked_salmon),
    allergen_safe(ratatouille),
    reset_profile.

% Жесткость ограничения: рецепт с аллергеном не попадает в рейтинг
% рекомендаций ни при каком балле.
test(allergen_excluded_from_ranking) :-
    default_profile,
    set_season(autumn),
    set_allergens([eggs]),
    ranked_recipes(Ranked),
    forall(member(_-Recipe, Ranked),
           \+ recipe_allergen(Recipe, eggs, _)),
    reset_profile.

:- end_tests(allergens).

% =====================================================================
:- begin_tests(equipment).
% =====================================================================

% Потребность в инвентаре выводится из шагов рецепта, а не хранится.
test(equipment_derived_from_steps) :-
    recipe_equipment(hummus, List),
    memberchk(blender, List),
    memberchk(pot, List).

% Отсутствие инвентаря выявляется и блокирует рецепт.
% Этот тест закрывает дефект, при котором проверка missing_equipment(R, [])
% ошибочно выполнялась всегда.
test(missing_equipment_detected) :-
    reset_profile,
    set_equipment([knife, bowl]),
    missing_equipment(hummus, Missing),
    Missing \== [],
    memberchk(blender, Missing),
    \+ equipment_ok(hummus),
    reset_profile.

test(equipment_ok_when_all_present) :-
    reset_profile,
    set_equipment([knife, bowl, blender, pot]),
    equipment_ok(hummus),
    reset_profile.

:- end_tests(equipment).

% =====================================================================
:- begin_tests(ingredients_and_substitutions).
% =====================================================================

% Строгая доступность: все ключевые продукты есть в кладовой.
test(can_cook_strict) :-
    reset_profile,
    set_pantry([tomato, basil, onion, olive_oil, vinegar, salt]),
    set_equipment([knife, bowl]),
    set_skill(novice),
    set_time_limit(60),
    can_cook(tomato_basil_salad),
    reset_profile.

% Нехватка ключевого продукта без замены блокирует рецепт.
test(missing_key_blocks) :-
    reset_profile,
    set_pantry([basil, onion, olive_oil, salt]),
    set_equipment([knife, bowl]),
    missing_key_ingredients(tomato_basil_salad, Missing),
    memberchk(tomato, Missing),
    \+ can_cook(tomato_basil_salad),
    reset_profile.

% Замена подбирается из таблицы и учитывает контекст блюда.
test(substitution_found) :-
    reset_profile,
    set_pantry([potato, carrot, egg, cucumber, yogurt, salt, pepper_black]),
    set_equipment([pot, knife, bowl]),
    set_skill(amateur),
    set_time_limit(90),
    best_substitution(olivier, sour_cream, yogurt, 1.0, good),
    reset_profile.

% ЗАМЕНА НЕ ОБХОДИТ ДИЕТУ: при веганской диете сливочное масло
% не может быть предложено как замена растительного.
test(substitution_respects_diet) :-
    reset_profile,
    set_pantry([egg, cheese, butter, salt]),
    set_diets([vegan]),
    \+ substitution_for(omelette, milk, butter, _, _),
    reset_profile.

% ЗАМЕНА НЕ ОБХОДИТ АЛЛЕРГИЮ.
test(substitution_respects_allergen) :-
    reset_profile,
    set_pantry([chickpeas, almond, garlic, lemon, olive_oil, cumin, salt]),
    set_allergens([nuts]),
    \+ substitution_for(_, _, almond, _, _),
    reset_profile.

% Приоритет качества замены: равноценная предпочитается допустимой.
test(substitution_quality_order) :-
    quality_rank(full, Full),
    quality_rank(good, Good),
    quality_rank(acceptable, Acceptable),
    quality_rank(emergency, Emergency),
    Full > Good,
    Good > Acceptable,
    Acceptable > Emergency.

% Почти доступные блюда выявляются вместе со списком нехватки.
test(nearly_cookable) :-
    reset_profile,
    set_pantry([basil, onion, olive_oil, vinegar, salt]),
    set_equipment([knife, bowl]),
    set_skill(amateur),
    set_time_limit(120),
    nearly_cookable(tomato_basil_salad, [tomato], 1),
    reset_profile.

:- end_tests(ingredients_and_substitutions).

% =====================================================================
:- begin_tests(scaling).
% =====================================================================

% Основные ингредиенты масштабируются линейно.
test(linear_scaling_of_main_ingredients) :-
    scale_recipe(borsch, 12, Items),
    memberchk(item(beef, Beef, g, key), Items),
    Beef =:= 1000,
    memberchk(item(potato, Potato, g, key), Items),
    Potato =:= 800.

% СПЕЦИИ МАСШТАБИРУЮТСЯ НЕЛИНЕЙНО: при удвоении порций количество
% соли растет меньше чем вдвое (коэффициент 2 в степени 0,7).
test(nonlinear_scaling_of_spices) :-
    scale_recipe(borsch, 6,  Base),
    scale_recipe(borsch, 12, Doubled),
    memberchk(item(salt, BaseSalt, tsp, spice), Base),
    memberchk(item(salt, DoubledSalt, tsp, spice), Doubled),
    DoubledSalt > BaseSalt,
    DoubledSalt < BaseSalt * 2.

% Масштабирование на исходное число порций не меняет количеств.
test(identity_scaling) :-
    scale_recipe(greek_salad, 2, Items),
    memberchk(item(tomato, 300, g, key), Items).

% Количества округляются до бытовой точности.
test(quantities_rounded) :-
    scale_recipe(greek_salad, 3, Items),
    forall(member(item(_, Qty, g, _), Items),
           ( Rest is Qty mod 5, Rest =:= 0 )).

% Список покупок содержит только отсутствующие продукты.
test(shopping_list_only_missing) :-
    reset_profile,
    set_pantry([tomato, basil, salt]),
    shopping_list(tomato_basil_salad, 2, List),
    \+ memberchk(buy(tomato, _, _), List),
    memberchk(buy(olive_oil, _, _), List),
    reset_profile.

:- end_tests(scaling).

% =====================================================================
:- begin_tests(flavor_and_season).
% =====================================================================

% Вкусовой профиль суммирует интенсивности по ингредиентам.
test(flavor_profile_nonempty) :-
    flavor_profile(greek_salad, Profile),
    Profile \== [],
    memberchk(salty-_, Profile).

% Сбалансированное блюдо получает высокую оценку и диагноз balanced.
test(balanced_dish) :-
    flavor_balance(borsch, Score, Diagnosis),
    Score > 0.7,
    Diagnosis == balanced.

% Блюдо с одним доминирующим вкусом диагностируется как несбалансированное.
test(dominated_dish) :-
    flavor_balance(apple_charlotte, _, Diagnosis),
    Diagnosis = dominated(_).

% Для доминирующего вкуса подбирается компенсирующий продукт.
test(balance_advice_available) :-
    reset_profile,
    flavor_balance(apple_charlotte, _, dominated(Taste)),
    counter_taste(Taste, Counter),
    once(balance_advice(apple_charlotte, advice(Taste, Counter, _))).

% Сезонность: зимний салат из летних овощей получает низкую оценку,
% а зимний суп из корнеплодов - высокую.
test(seasonal_score_depends_on_season) :-
    set_season(winter),
    seasonal_score(greek_salad, SaladWinter),
    seasonal_score(borsch, BorschWinter),
    set_season(summer),
    seasonal_score(greek_salad, SaladSummer),
    clear_season,
    SaladSummer > SaladWinter,
    BorschWinter > SaladWinter.

% Круглогодичные продукты считаются сезонными в любой сезон.
test(all_year_products) :-
    in_season(onion, winter),
    in_season(onion, summer),
    \+ in_season(strawberry, winter).

% Продукты вне сезона перечисляются явно.
test(out_of_season_listed) :-
    set_season(winter),
    out_of_season_products(greek_salad, List),
    memberchk(cucumber, List),
    clear_season.

:- end_tests(flavor_and_season).

% =====================================================================
:- begin_tests(compatibility).
% =====================================================================

% Отношение несовместимости симметрично, хотя в базе знаний
% хранится только одно направление.
test(conflict_is_symmetric, [nondet]) :-
    products_conflict(milk, cod, _),
    products_conflict(cod, milk, _).

% Причина конфликта возвращается вместе с самим фактом конфликта.
test(conflict_has_reason, [nondet]) :-
    products_conflict(milk, tomato, Reason),
    atom(Reason),
    Reason \== ''.

% В рецептах базы знаний конфликтов нет: база знаний непротиворечива
% по критерию пищевой совместимости.
test(kb_recipes_have_no_conflicts) :-
    forall(recipe(Recipe, _, _, _, _, _, _),
           recipe_conflicts(Recipe, [])).

% Конфликт внутри меню выявляется, даже если каждое блюдо
% само по себе бесконфликтно.
test(menu_conflict_detected) :-
    menu_conflicts([omelette, cod_steamed], Conflicts),
    Conflicts \== [].

test(menu_without_conflicts) :-
    menu_conflicts([borsch, greek_salad], []).

:- end_tests(compatibility).

% =====================================================================
:- begin_tests(forward_chaining).
% =====================================================================

% Прямой вывод достигает неподвижной точки за конечное число итераций.
test(reaches_fixpoint) :-
    default_profile,
    set_season(autumn),
    forward_chain(Cycles, FactCount),
    Cycles > 1,
    Cycles < 20,
    FactCount > 0.

% Повторный прогон на том же профиле дает тот же результат:
% прямой вывод детерминирован.
test(idempotent) :-
    default_profile,
    set_season(autumn),
    forward_chain(_, First),
    forward_chain(_, Second),
    First =:= Second.

% Многоуровневый вывод: факт priority_recipe/2 выводится правилом p5
% из заключений правил p1 и p2, то есть НЕ на первой итерации.
% Это и подтверждает необходимость цикла, а не однократного прохода.
test(multilevel_inference, [nondet]) :-
    default_profile,
    set_season(autumn),
    add_pantry_item(champignon, 200),
    forward_chain(_, _),
    wm(priority_recipe(_, _)),
    wm_cycle(priority_recipe(Recipe, Product), Cycle),
    Cycle >= 2,
    wm(use_first(Product)),
    wm(available(Recipe)),
    reset_profile.

% У каждого выведенного факта зафиксировано породившее его правило.
test(every_fact_has_origin) :-
    default_profile,
    set_season(autumn),
    forward_chain(_, _),
    forall(wm(Fact),
           ( wm_origin(Fact, Id),
             production(Id, _, _, _) )),
    reset_profile.

% Рабочая память очищается перед каждым прогоном: заключения,
% относящиеся к прежнему составу кладовой, не сохраняются.
test(working_memory_is_reset) :-
    default_profile,
    set_season(autumn),
    forward_chain(_, _),
    wm(available(pasta_pomodoro)),
    remove_pantry_item(pasta),
    forward_chain(_, _),
    \+ wm(available(pasta_pomodoro)),
    reset_profile.

:- end_tests(forward_chaining).

% =====================================================================
:- begin_tests(frames).
% =====================================================================

% Наследование слота от фрейма-класса.
test(slot_inherited) :-
    slot_value_with_origin(greek_salad, tableware, 'салатник', inherited(salad_dish)).

% Значение по умолчанию, когда собственного значения нет ни у одного предка.
test(slot_default_used) :-
    slot_value_with_origin(pasta_pomodoro, oven_required, no, default(dish)).

% Переопределение на уровне экземпляра имеет наивысший приоритет:
% винегрет наследует класс салата, но подача задана явно.
test(instance_override_wins) :-
    slot_value_with_origin(vinaigrette, serve_temp, cold, override).

% Демон вычисляет значение слота из базы знаний, а не хранит его.
test(demon_computes_slot) :-
    slot_value_with_origin(borsch, kcal, Kcal, computed(dish, recipe_kcal_per_portion)),
    integer(Kcal),
    Kcal > 0.

% Вычислимый слот согласован с исходными фактами по определению:
% демон обращается к тем же фактам, что и логические правила.
test(demon_consistent_with_facts) :-
    slot_value(borsch, cooking_time, Time),
    recipe(borsch, _, _, Time, _, _, _).

% Иерархия фреймов обходится рекурсивно до корня.
test(frame_ancestors, [nondet]) :-
    frame_ancestor(soup_dish, dish),
    frame_ancestor(soup_dish, food_object),
    \+ frame_ancestor(dish, soup_dish).

% Привязка экземпляров к фреймам выводится, а не задается фактами.
test(instance_binding_derived) :-
    instance_of(borsch, soup_dish),
    instance_of(greek_salad, salad_dish),
    instance_of(salmon, perishable_object),
    instance_of(rice, storable_object).

% Фреймовое описание содержит все слоты иерархии.
test(describe_instance_complete, [nondet]) :-
    describe_instance(borsch, Description),
    memberchk(slot(serve_temp, _, _), Description),
    memberchk(slot(kcal, _, _), Description),
    memberchk(slot(ingredients, _, _), Description),
    length(Description, Length),
    Length >= 15.

:- end_tests(frames).

% =====================================================================
:- begin_tests(explanations).
% =====================================================================

% Метаинтерпретатор доказывает ту же цель, что и штатная машина вывода.
test(meta_interpreter_agrees_with_prolog) :-
    default_profile,
    set_season(autumn),
    ( can_cook(olivier) -> Direct = true ; Direct = false ),
    ( solve(can_cook(olivier), _) -> Meta = true ; Meta = false ),
    Direct == Meta.

% Дерево доказательства непустое и имеет нетривиальную глубину.
test(proof_tree_structure) :-
    default_profile,
    set_season(autumn),
    solve(can_cook(olivier), Proof),
    proof_depth(Proof, Depth),
    proof_size(Proof, Size),
    Depth >= 2,
    Size >= 5.

% Недоказуемая цель не порождает дерева.
test(unprovable_goal, [fail]) :-
    reset_profile,
    solve(can_cook(risotto_mushroom), _).

% Объяснение рекомендации возвращает непустой текст.
test(recommendation_explained) :-
    default_profile,
    set_season(autumn),
    explain_recommendation(pasta_pomodoro, Lines),
    Lines \== [],
    forall(member(Line, Lines), atom(Line)).

% Объяснение отказа перечисляет все нарушенные ограничения,
% а не только первое из них.
test(rejection_lists_all_reasons) :-
    default_profile,
    set_diets([vegan]),
    set_time_limit(30),
    findall(Reason, rejected(borsch, Reason), Reasons),
    length(Reasons, Count),
    Count >= 2,
    memberchk(time(_, _), Reasons),
    memberchk(diet(vegan, _), Reasons),
    reset_profile.

% Причина отказа по категории указывает саму категорию.
test(rejection_names_category, [nondet]) :-
    reset_profile,
    set_diets([vegan]),
    reason_text(diet(vegan, beef), Text),
    sub_atom(Text, _, _, _, 'категории'),
    reset_profile.

% Пояснение к списку покупок содержит пересчитанные количества.
test(shopping_explained) :-
    reset_profile,
    set_pantry([tomato, salt]),
    explain_shopping(tomato_basil_salad, 4, Lines),
    length(Lines, Length),
    Length >= 2,
    reset_profile.

:- end_tests(explanations).

% =====================================================================
:- begin_tests(ranking).
% =====================================================================

% Рейтинг упорядочен по убыванию оценки.
test(ranking_is_sorted) :-
    default_profile,
    set_season(autumn),
    ranked_recipes(Ranked),
    Ranked \== [],
    forall(append(_, [A-_, B-_ | _], Ranked), A >= B).

% В рейтинг попадают только выполнимые рецепты.
test(ranking_contains_only_feasible) :-
    default_profile,
    set_season(autumn),
    ranked_recipes(Ranked),
    forall(member(_-Recipe, Ranked),
           ( feasible(Recipe),
             missing_key_ingredients(Recipe, []) )).

% Оценка лежит в диапазоне от 0 до 100.
test(score_in_range) :-
    default_profile,
    set_season(autumn),
    forall(recipe(Recipe, _, _, _, _, _, _),
           ( recipe_score(Recipe, Score, _),
             Score >= 0,
             Score =< 100 )).

% Жесткое ограничение не обходится высокой оценкой: при лимите
% времени 20 минут длинные блюда исчезают из рейтинга независимо
% от того, какой балл они получили бы.
test(hard_constraint_beats_score) :-
    default_profile,
    set_season(autumn),
    set_time_limit(20),
    ranked_recipes(Ranked),
    forall(member(_-Recipe, Ranked),
           ( recipe(Recipe, _, _, Time, _, _, _), Time =< 20 )),
    reset_profile.

% Веса оценки в сумме дают единицу: иначе максимальный достижимый
% балл не равнялся бы 100 и шкала теряла бы смысл.
test(weights_sum_to_one) :-
    findall(W, score_weight(_, W), Weights),
    sum_list(Weights, Sum),
    abs(Sum - 1.0) < 0.0001.

% Запрошенное число рекомендаций не превышается.
test(top_n_respects_limit) :-
    default_profile,
    set_season(autumn),
    top_recommendations(3, Top),
    length(Top, Length),
    Length =< 3.

:- end_tests(ranking).

% =====================================================================
:- begin_tests(knowledge_base_integrity).
% =====================================================================

% Все категории, кроме корневой, ссылаются на существующего родителя.
test(category_parents_exist) :-
    forall(( category(_, _, Parent), Parent \== root ),
           category(Parent, _, _)).

% Категория каждого продукта существует в иерархии.
test(product_categories_exist) :-
    forall(product(_, _, Category, _, _, _),
           category(Category, _, _)).

% Все ингредиенты рецептов - существующие продукты.
test(ingredients_are_known_products) :-
    forall(ingredient(_, Product, _, _, _),
           product(Product, _, _, _, _, _)).

% Все рецепты, упомянутые в ингредиентах и шагах, существуют.
test(recipe_references_valid) :-
    forall(ingredient(Recipe, _, _, _, _),
           recipe(Recipe, _, _, _, _, _, _)),
    forall(step(Recipe2, _, _, _),
           recipe(Recipe2, _, _, _, _, _, _)).

% Инвентарь, упомянутый в шагах, описан в базе знаний.
test(equipment_references_valid) :-
    forall(step(_, _, _, Equipment),
           equipment(Equipment, _, _)).

% У каждого рецепта есть хотя бы один ключевой ингредиент и один шаг.
test(every_recipe_is_complete) :-
    forall(recipe(Recipe, _, _, _, _, _, _),
           ( once(ingredient(Recipe, _, _, _, key)),
             once(step(Recipe, _, _, _)) )).

% Нумерация шагов каждого рецепта непрерывна и начинается с единицы.
test(step_numbering_is_contiguous) :-
    forall(recipe(Recipe, _, _, _, _, _, _),
           ( setof(N, T^E^step(Recipe, N, T, E), Numbers),
             length(Numbers, Count),
             numlist(1, Count, Numbers) )).

% Продукты в таблице замен существуют, и продукт не заменяет сам себя.
test(substitutions_valid) :-
    forall(substitute(From, To, Ratio, _, Quality),
           ( product(From, _, _, _, _, _),
             product(To, _, _, _, _, _),
             From \== To,
             Ratio > 0,
             quality_rank(Quality, _) )).

% Продукты в таблице несовместимости существуют.
test(incompatibilities_valid) :-
    forall(incompatible(A, B, _),
           ( product(A, _, _, _, _, _),
             product(B, _, _, _, _, _),
             A \== B )).

% Запреты диет ссылаются на существующие категории и продукты.
test(diet_restrictions_valid) :-
    forall(diet_forbids_category(Diet, Category),
           ( diet(Diet, _, _), category(Category, _, _) )),
    forall(diet_forbids_product(Diet2, Product),
           ( diet(Diet2, _, _), product(Product, _, _, _, _, _) )).

% Каждый класс блюда отображается во фрейм.
test(dish_classes_mapped_to_frames) :-
    forall(recipe(_, _, _, _, _, _, Class),
           dish_class_frame(Class, _)).

% Классы времени приготовления покрывают шкалу без разрывов:
% у каждого рецепта определен ровно один класс времени.
test(time_classes_cover_all_recipes) :-
    forall(recipe(Recipe, _, _, _, _, _, _),
           ( findall(Class, time_class(Recipe, Class), Classes),
             length(Classes, 1) )).

% Калорийность каждого рецепта вычислима и положительна.
test(kcal_computable_for_all_recipes) :-
    forall(recipe(Recipe, _, _, _, _, _, _),
           ( recipe_kcal_per_portion(Recipe, Kcal),
             Kcal > 0 )).

% Идентификаторы продуктов и рецептов уникальны.
test(identifiers_are_unique) :-
    findall(P, product(P, _, _, _, _, _), Products),
    sort(Products, SortedProducts),
    length(Products, Count),
    length(SortedProducts, Count),
    findall(R, recipe(R, _, _, _, _, _, _), Recipes),
    sort(Recipes, SortedRecipes),
    length(Recipes, RecipeCount),
    length(SortedRecipes, RecipeCount).

:- end_tests(knowledge_base_integrity).
