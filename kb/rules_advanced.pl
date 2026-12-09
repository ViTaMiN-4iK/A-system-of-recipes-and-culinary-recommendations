% =====================================================================
% rules_advanced.pl
% Вариант 30. Система рецептов и кулинарных рекомендаций
%
% Назначение файла: правила, реализующие сложные аспекты предметной
% области, перечисленные в задании варианта 30:
%   - учет сезонности продуктов;
%   - баланс вкусов блюда;
%   - масштабирование рецепта на произвольное число порций;
%   - пищевая совместимость продуктов внутри блюда и внутри меню;
%   - интегральная оценка рецепта и построение рейтинга рекомендаций.
%
% В отличие от rules_core.pl, правила этого файла возвращают не
% логическое значение, а количественную оценку в диапазоне [0, 1],
% которая затем сворачивается в единый балл линейной комбинацией
% с весовыми коэффициентами.
% =====================================================================
:- encoding(utf8).

% =====================================================================
% 1. СЕЗОННОСТЬ
% =====================================================================

% season_override(?Сезон)
% Принудительная установка сезона. Нужна для воспроизводимости
% автоматических тестов: без нее результат проверки сезонных правил
% зависел бы от даты запуска тестов.
:- dynamic season_override/1.

% current_season(-Сезон)
% Текущий сезон определяется по системным часам, если не задано
% принудительное значение.
current_season(Season) :-
    season_override(Season),
    !.
current_season(Season) :-
    get_time(Stamp),
    stamp_date_time(Stamp, date(_, Month, _, _, _, _, _, _, _), local),
    month_season(Month, Season).

set_season(Season) :-
    retractall(season_override(_)),
    assertz(season_override(Season)).

clear_season :-
    retractall(season_override(_)).

% in_season(+Продукт, +Сезон)
% Круглогодичные продукты считаются сезонными всегда.
in_season(Product, _) :-
    product(Product, _, _, _, _, all_year),
    !.
in_season(Product, Season) :-
    product(Product, _, _, _, _, Seasons),
    is_list(Seasons),
    memberchk(Season, Seasons).

% out_of_season_products(+Рецепт, -Список)
% Ингредиенты рецепта, не характерные для текущего сезона.
% Такие продукты зимой либо недоступны, либо тепличные - качество
% блюда снижается, что и отражает сезонная составляющая оценки.
out_of_season_products(Recipe, List) :-
    current_season(Season),
    setof_or_empty(Product,
                   Q^U^R^( ingredient(Recipe, Product, Q, U, R),
                           R \== spice,
                           \+ in_season(Product, Season) ),
                   List).

% seasonal_score(+Рецепт, -Оценка)
% Доля сезонных ингредиентов среди основных (специи не учитываются,
% так как они хранятся долго и сезонности не имеют).
seasonal_score(Recipe, Score) :-
    current_season(Season),
    findall(Product,
            ( ingredient(Recipe, Product, _, _, Role), Role \== spice ),
            All),
    length(All, Total),
    (   Total =:= 0
    ->  Score = 1.0
    ;   include(in_season_now(Season), All, InSeason),
        length(InSeason, N),
        % Округление до двух знаков: точность выше бытовой здесь
        % не нужна, а длинные дроби засоряют вывод фреймовых слотов.
        Score is round(N * 100 / Total) / 100
    ).

in_season_now(Season, Product) :-
    in_season(Product, Season).

% =====================================================================
% 2. БАЛАНС ВКУСОВ
% =====================================================================

% recipe_taste(+Рецепт, ?Вкус, -Интенсивность)
% Суммарная интенсивность одного вкуса в блюде.
recipe_taste(Recipe, Taste, Total) :-
    taste_kind(Taste),
    findall(I,
            ( ingredient(Recipe, Product, _, _, _),
              flavor(Product, Taste, I) ),
            List),
    sum_list(List, Total).

taste_kind(sweet).
taste_kind(sour).
taste_kind(salty).
taste_kind(bitter).
taste_kind(umami).
taste_kind(spicy).

% flavor_profile(+Рецепт, -Профиль)
% Профиль блюда - список Вкус-Интенсивность, из которого исключены
% вкусы с нулевой интенсивностью.
flavor_profile(Recipe, Profile) :-
    findall(Taste-Total,
            ( recipe_taste(Recipe, Taste, Total), Total > 0 ),
            Profile).

% flavor_balance(+Рецепт, -Оценка, -Диагноз)
% Оценка баланса складывается из двух составляющих:
%   разнообразие - сколько разных вкусов присутствует в блюде
%                  (четыре и более считаются полным разнообразием);
%   доминирование - насколько один вкус подавляет остальные.
% Диагноз - словесная характеристика для модуля объяснений:
%   balanced          - вкус сбалансирован;
%   dominated(Вкус)   - один вкус подавляет остальные;
%   flat              - вкусовая палитра слишком бедная.
flavor_balance(Recipe, Score, Diagnosis) :-
    flavor_profile(Recipe, Profile),
    (   Profile == []
    ->  Score = 0.2,
        Diagnosis = flat
    ;   pairs_values(Profile, Values),
        sum_list(Values, Sum),
        length(Profile, Distinct),
        max_list(Values, MaxValue),
        MaxShare is MaxValue / Sum,
        Diversity is min(Distinct, 4) / 4,
        DominancePenalty is max(0, MaxShare - 0.5) / 0.5,
        Score is Diversity * (1 - 0.5 * DominancePenalty),
        flavor_diagnosis(Profile, Distinct, MaxShare, MaxValue, Diagnosis)
    ).

flavor_diagnosis(_, Distinct, _, _, flat) :-
    Distinct =< 1,
    !.
flavor_diagnosis(Profile, _, MaxShare, MaxValue, dominated(Taste)) :-
    MaxShare > 0.6,
    !,
    memberchk(Taste-MaxValue, Profile).
flavor_diagnosis(_, _, _, _, balanced).

% balance_advice(+Рецепт, -Совет)
% Рекомендация по исправлению вкусового дисбаланса. Правило опирается
% на кулинарное эвристическое знание о том, какой вкус компенсирует
% какой, и предлагает конкретный продукт из базы знаний.
balance_advice(Recipe, advice(Taste, Counter, Product)) :-
    flavor_balance(Recipe, _, dominated(Taste)),
    counter_taste(Taste, Counter),
    flavor(Product, Counter, Intensity),
    Intensity >= 3,
    \+ ingredient(Recipe, Product, _, _, _),
    \+ ( user_diet(Diet), forbidden_for_diet(Product, Diet) ),
    \+ ( user_allergen(Allergen), allergen_product(Allergen, Product) ).

counter_taste(sweet,  sour).
counter_taste(sour,   sweet).
counter_taste(salty,  sour).
counter_taste(bitter, sweet).
counter_taste(umami,  sour).
counter_taste(spicy,  sweet).

% =====================================================================
% 3. ПИЩЕВАЯ СОВМЕСТИМОСТЬ
% =====================================================================

% products_conflict(?A, ?B, -Причина)
% Симметричное замыкание отношения incompatible/3. Хранение одного
% направления и вывод второго правилом исключает ситуацию, когда
% пара описана в базе знаний только в одну сторону.
products_conflict(A, B, Reason) :-
    incompatible(A, B, Reason).
products_conflict(A, B, Reason) :-
    incompatible(B, A, Reason).

% recipe_conflicts(+Рецепт, -Список)
% Конфликтующие пары внутри одного блюда. Условие A @< B отсекает
% дублирование пары в обратном порядке.
recipe_conflicts(Recipe, Conflicts) :-
    setof_or_empty(conflict(A, B, Reason),
                   ( ingredient(Recipe, A, _, _, _),
                     ingredient(Recipe, B, _, _, _),
                     A @< B,
                     products_conflict(A, B, Reason) ),
                   Conflicts).

% substitution_safe(+Рецепт, +Исходный, +Заменитель)
% Замена не должна создавать конфликт совместимости с продуктами,
% уже входящими в рецепт. Без этой проверки система могла бы
% предложить заменить сливки молоком в блюде с томатами.
substitution_safe(Recipe, Product, Sub) :-
    \+ ( ingredient(Recipe, Other, _, _, _),
         Other \== Product,
         products_conflict(Sub, Other, _) ).

% menu_conflicts(+СписокРецептов, -Список)
% Проверка совместимости блюд в составе одного меню: конфликт может
% возникнуть не внутри блюда, а между блюдами, подаваемыми вместе.
menu_conflicts(Recipes, Conflicts) :-
    setof_or_empty(menu_conflict(R1, R2, A, B, Reason),
                   ( member(R1, Recipes),
                     member(R2, Recipes),
                     R1 @< R2,
                     ingredient(R1, A, _, _, _),
                     ingredient(R2, B, _, _, _),
                     products_conflict(A, B, Reason) ),
                   Conflicts).

% =====================================================================
% 4. МАСШТАБИРОВАНИЕ РЕЦЕПТА
% =====================================================================

% scale_recipe(+Рецепт, +ЦелевыеПорции, -Список)
% Пересчет количеств на требуемое число порций.
%
% Специи масштабируются НЕЛИНЕЙНО - с показателем 0,7 вместо 1,0.
% Это известная кулинарная поправка: при удвоении объема блюда
% количество соли и пряностей удваивать нельзя, иначе блюдо
% становится пересоленным, так как интенсивность восприятия вкуса
% растет медленнее массы продукта.
scale_recipe(Recipe, TargetPortions, Items) :-
    recipe(Recipe, _, _, _, _, BasePortions, _),
    TargetPortions > 0,
    Factor is TargetPortions / BasePortions,
    findall(item(Product, ScaledQty, Unit, Role),
            ( ingredient(Recipe, Product, Qty, Unit, Role),
              scale_quantity(Role, Qty, Factor, Unit, ScaledQty) ),
            Items).

scale_quantity(spice, Qty, Factor, Unit, Scaled) :-
    !,
    SpiceFactor is Factor ** 0.7,
    Raw is Qty * SpiceFactor,
    round_quantity(Unit, Raw, Scaled).
scale_quantity(_, Qty, Factor, Unit, Scaled) :-
    Raw is Qty * Factor,
    round_quantity(Unit, Raw, Scaled).

% round_quantity(+Единица, +Значение, -Округленное)
% Округление до бытовой точности: граммы и миллилитры - до 5,
% штуки - до целого (но не меньше одной), ложки - до 0,5.
round_quantity(g, Raw, Rounded) :-
    !,
    Rounded is max(5, round(Raw / 5) * 5).
round_quantity(ml, Raw, Rounded) :-
    !,
    Rounded is max(5, round(Raw / 5) * 5).
round_quantity(pc, Raw, Rounded) :-
    !,
    Rounded is max(1, round(Raw)).
round_quantity(_, Raw, Rounded) :-
    Rounded is max(0.5, round(Raw * 2) / 2).

% shopping_list(+Рецепт, +Порции, -Список)
% Список покупок: только отсутствующие продукты, в количестве,
% пересчитанном на требуемое число порций.
shopping_list(Recipe, Portions, List) :-
    scale_recipe(Recipe, Portions, Items),
    findall(buy(Product, Qty, Unit),
            ( member(item(Product, Qty, Unit, Role), Items),
              Role \== optional,
              \+ has_product(Product, _) ),
            List).

% =====================================================================
% 5. ИНТЕГРАЛЬНАЯ ОЦЕНКА РЕЦЕПТА
% =====================================================================

% coverage(+Рецепт, -Оценка)
% Степень обеспеченности рецепта продуктами из кладовой. Продукт,
% доступный только через замену, учитывается с понижающим
% коэффициентом 0,6 - замена работает, но хуже оригинала.
coverage(Recipe, Score) :-
    findall(Product,
            ( ingredient(Recipe, Product, _, _, Role), Role \== optional ),
            All),
    length(All, Total),
    (   Total =:= 0
    ->  Score = 1.0
    ;   include(product_present, All, Present),
        length(Present, NPresent),
        findall(P,
                ( member(P, All),
                  \+ has_product(P, _),
                  substitution_for(Recipe, P, _, _, _) ),
                Substituted),
        length(Substituted, NSub),
        Score is (NPresent + 0.6 * NSub) / Total
    ).

product_present(Product) :-
    has_product(Product, _).

% time_fit(+Рецепт, -Оценка)
% Соответствие времени приготовления ожиданиям пользователя.
% Если лимит задан, предпочтение получают блюда с запасом по времени;
% если лимит не задан, оценка выводится из качественного класса
% времени приготовления.
time_fit(Recipe, Score) :-
    recipe(Recipe, _, _, Time, _, _, _),
    (   user_time_limit(Limit),
        Limit > 0
    ->  Raw is (Limit - Time) / Limit,
        Score is max(0.0, min(1.0, Raw))
    ;   time_class(Recipe, Class),
        time_class_score(Class, Score)
    ).

time_class_score(fast,   1.0).
time_class_score(medium, 0.7).
time_class_score(long,   0.4).

% skill_fit(+Рецепт, -Оценка)
% Наилучшую оценку получает блюдо, сложность которого совпадает
% с уровнем навыка: слишком простые блюда не развивают пользователя,
% слишком сложные отсекаются жестким ограничением в feasible/1.
skill_fit(Recipe, Score) :-
    recipe(Recipe, _, _, _, Difficulty, _, _),
    difficulty_rank(Difficulty, DiffRank),
    (   user_skill(Skill)
    ->  skill_rank(Skill, _, SkillRank)
    ;   SkillRank = 2
    ),
    Gap is SkillRank - DiffRank,
    Score is max(0.3, 1.0 - 0.15 * abs(Gap)).

% substitution_penalty(+Рецепт, -Штраф)
% Штраф за замены: чем ниже качество замены, тем выше штраф.
substitution_penalty(Recipe, Penalty) :-
    substitution_plan(Recipe, Plan),
    findall(P,
            ( member(sub(_, _, _, Quality), Plan),
              quality_rank(Quality, Rank),
              P is (4 - Rank) * 0.04 ),
            Penalties),
    sum_list(Penalties, Penalty).

% conflict_penalty(+Рецепт, -Штраф)
conflict_penalty(Recipe, Penalty) :-
    recipe_conflicts(Recipe, Conflicts),
    length(Conflicts, N),
    Penalty is N * 0.15.

% recipe_score(+Рецепт, -Балл, -Составляющие)
% Интегральная оценка рецепта по шкале от 0 до 100.
%
% Веса подобраны из содержательных соображений: главное для
% пользователя - можно ли приготовить блюдо из того, что есть
% (вес 0,35), далее - вкусовое качество результата (0,20), затем
% равные по значимости сезонность, время и соответствие навыку.
% Веса вынесены в отдельные факты, что позволяет менять политику
% рекомендаций без правки самого правила оценки.
score_weight(coverage,  0.35).
score_weight(flavor,    0.20).
score_weight(seasonal,  0.15).
score_weight(time,      0.15).
score_weight(skill,     0.15).

recipe_score(Recipe, Score, components(Cov, Flav, Seas, TimeF, SkillF, Penalty)) :-
    recipe(Recipe, _, _, _, _, _, _),
    coverage(Recipe, Cov),
    flavor_balance(Recipe, Flav, _),
    seasonal_score(Recipe, Seas),
    time_fit(Recipe, TimeF),
    skill_fit(Recipe, SkillF),
    substitution_penalty(Recipe, SubPen),
    conflict_penalty(Recipe, ConPen),
    Penalty is SubPen + ConPen,
    score_weight(coverage, WC),
    score_weight(flavor,   WF),
    score_weight(seasonal, WS),
    score_weight(time,     WT),
    score_weight(skill,    WK),
    Raw is WC * Cov + WF * Flav + WS * Seas + WT * TimeF + WK * SkillF - Penalty,
    Bounded is max(0.0, min(1.0, Raw)),
    Score is round(Bounded * 1000) / 10.

% =====================================================================
% 6. ПОСТРОЕНИЕ РЕЙТИНГА РЕКОМЕНДАЦИЙ
% =====================================================================

% ranked_recipes(-Список)
% Все выполнимые рецепты, упорядоченные по убыванию интегральной
% оценки. Жесткие ограничения проверяются ДО расчета оценки:
% невыполнимый рецепт не оценивается вообще, поэтому высокий балл
% никогда не может вернуть его в выдачу.
ranked_recipes(Ranked) :-
    findall(Score-Recipe,
            ( feasible(Recipe),
              missing_key_ingredients(Recipe, []),
              recipe_score(Recipe, Score, _) ),
            Pairs),
    sort(0, @>=, Pairs, Ranked).

% recommend(-Рецепт, -Балл)
% Перебор рекомендаций в порядке убывания оценки.
recommend(Recipe, Score) :-
    ranked_recipes(Ranked),
    member(Score-Recipe, Ranked).

% top_recommendations(+N, -Список)
top_recommendations(N, Top) :-
    ranked_recipes(Ranked),
    length(Ranked, Len),
    Take is min(N, Len),
    length(Top, Take),
    append(Top, _, Ranked).

% recommendation_card(+Рецепт, -Карточка)
% Полное описание рекомендации одним термом - структура, которую
% интерфейсный слой выводит пользователю без дополнительных запросов
% к базе знаний. Такая группировка сокращает число обращений
% из Python к Prolog с нескольких десятков до одного на рецепт.
recommendation_card(Recipe,
                    card(Recipe, Name, Cuisine, Time, TimeClass, Difficulty,
                         Portions, Kcal, Score, Components, Plan, MissingSpices,
                         OutOfSeason, Diagnosis, Conflicts)) :-
    recipe(Recipe, Name, Cuisine, Time, Difficulty, Portions, _),
    time_class(Recipe, TimeClass),
    recipe_kcal_per_portion(Recipe, Kcal),
    recipe_score(Recipe, Score, Components),
    substitution_plan(Recipe, Plan),
    missing_spices(Recipe, MissingSpices),
    out_of_season_products(Recipe, OutOfSeason),
    flavor_balance(Recipe, _, Diagnosis),
    recipe_conflicts(Recipe, Conflicts).
