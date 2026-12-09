% =====================================================================
% explain.pl
% Вариант 30. Система рецептов и кулинарных рекомендаций
%
% Назначение файла: модуль объяснений. Экспертная система, которая
% выдает заключение без обоснования, бесполезна: пользователь не может
% ни проверить вывод, ни понять, какие сведения о себе нужно уточнить.
% Поэтому реализованы два уровня объяснения:
%
%   Уровень 1. МЕТАИНТЕРПРЕТАТОР - воспроизводит работу машины вывода
%   Prolog, попутно собирая дерево доказательства. Отвечает на вопрос
%   "как именно получено заключение" и дает формальную трассу вывода.
%
%   Уровень 2. СОДЕРЖАТЕЛЬНОЕ ОБЪЯСНЕНИЕ - формулирует причины на
%   естественном языке в терминах предметной области. Отвечает на
%   вопросы "почему это блюдо рекомендовано" и "почему то блюдо
%   отклонено".
%
% Первый уровень предназначен для разработчика и отладки базы знаний,
% второй - для конечного пользователя.
% =====================================================================
:- encoding(utf8).

% =====================================================================
% 1. МЕТАИНТЕРПРЕТАТОР С ПОСТРОЕНИЕМ ДЕРЕВА ДОКАЗАТЕЛЬСТВА
% =====================================================================

% explainable(?Имя/?Арность)
% Реестр предикатов, которые метаинтерпретатор раскрывает до их
% определений. Все остальные цели считаются элементарными и
% включаются в дерево как факты.
%
% Реестр нужен по двум причинам. Во-первых, раскрывать служебные
% предикаты вроде findall/3 или арифметики бессмысленно - дерево
% вывода разрастется на порядки и перестанет читаться. Во-вторых,
% clause/2 неприменим к встроенным предикатам и попытка раскрыть их
% завершилась бы ошибкой permission_error.
explainable(can_cook/1).
explainable(feasible/1).
explainable(diets_ok/1).
explainable(recipe_suits_diet/2).
explainable(forbidden_for_diet/2).
explainable(diet_restriction/3).
explainable(diet_blocker/3).
explainable(product_category/2).
explainable(is_subcategory/2).
explainable(allergen_safe/1).
explainable(recipe_allergen/3).
explainable(skill_sufficient/1).
explainable(time_fits/1).
explainable(time_class/2).
explainable(equipment_ok/1).
explainable(substitution_for/5).
explainable(best_substitution/5).
explainable(can_cook_with_substitutions/2).
explainable(perishable/1).
explainable(in_season/2).

explainable_goal(Goal) :-
    callable(Goal),
    functor(Goal, Name, Arity),
    explainable(Name/Arity).

% solve(+Цель, -Дерево)
% Метаинтерпретатор. Структура дерева:
%   and(Л, П)            - конъюнкция подцелей
%   derived(Цель, Дерево)- цель доказана правилом, Дерево - вывод тела
%   fact(Цель)           - цель доказана как элементарная
%   not_provable(Цель)   - цель недоказуема (отрицание по неудаче)
%   all_hold(Условие, Цель) - проверка forall/2
%
% Порядок предложений критичен: разбор составных конструкций идет до
% обращения к реестру explainable/1, а отсечения не дают вернуться
% к следующему предложению и обработать, например, конъюнкцию как
% элементарный факт.
solve(Goal, _) :-
    var(Goal),
    !,
    throw(error(instantiation_error, solve/2)).
solve(true, true) :-
    !.
solve((A, B), and(ProofA, ProofB)) :-
    !,
    solve(A, ProofA),
    solve(B, ProofB).
% Условная конструкция разбирается ДО дизъюнкции: у терма
% (Условие -> Тогда ; Иначе) главный функтор - точка с запятой,
% и предложение для дизъюнкции перехватило бы его, потеряв
% семантику отсечения в условии.
solve((Condition -> Then ; Else), Proof) :-
    !,
    (   call(Condition)
    ->  solve(Then, ProofThen),
        Proof = if_then(Condition, ProofThen)
    ;   solve(Else, ProofElse),
        Proof = if_else(Condition, ProofElse)
    ).
solve((Condition -> Then), if_then(Condition, Proof)) :-
    !,
    call(Condition),
    solve(Then, Proof).
solve((A ; B), Proof) :-
    !,
    (   solve(A, Proof)
    ;   solve(B, Proof)
    ).
solve(\+ A, not_provable(A)) :-
    !,
    \+ call(A).
solve(forall(Cond, Action), all_hold(Cond, Action)) :-
    !,
    forall(Cond, Action).
solve(Goal, derived(Goal, Proof)) :-
    explainable_goal(Goal),
    !,
    clause(Goal, Body),
    solve(Body, Proof).
solve(Goal, fact(Goal)) :-
    call(Goal).

% proof_depth(+Дерево, -Глубина)
% Глубина дерева доказательства - количественная характеристика
% сложности вывода, используется в экспериментальной части работы.
proof_depth(true, 0) :- !.
proof_depth(and(A, B), D) :-
    !,
    proof_depth(A, DA),
    proof_depth(B, DB),
    D is max(DA, DB).
proof_depth(derived(_, P), D) :-
    !,
    proof_depth(P, DP),
    D is DP + 1.
proof_depth(if_then(_, P), D) :-
    !,
    proof_depth(P, D).
proof_depth(if_else(_, P), D) :-
    !,
    proof_depth(P, D).
proof_depth(_, 1).

% proof_size(+Дерево, -Количество)
% Число узлов дерева - вторая метрика сложности вывода.
proof_size(true, 0) :- !.
proof_size(and(A, B), N) :-
    !,
    proof_size(A, NA),
    proof_size(B, NB),
    N is NA + NB.
proof_size(derived(_, P), N) :-
    !,
    proof_size(P, NP),
    N is NP + 1.
proof_size(if_then(_, P), N) :-
    !,
    proof_size(P, NP),
    N is NP + 1.
proof_size(if_else(_, P), N) :-
    !,
    proof_size(P, NP),
    N is NP + 1.
proof_size(_, 1).

% =====================================================================
% 2. ТЕКСТОВОЕ ПРЕДСТАВЛЕНИЕ ДЕРЕВА ДОКАЗАТЕЛЬСТВА
% =====================================================================

% proof_lines(+Дерево, -Строки)
% Дерево доказательства в виде списка строк с отступами.
proof_lines(Proof, Lines) :-
    proof_lines(Proof, 0, Lines).

proof_lines(true, _, []) :- !.
proof_lines(and(A, B), Level, Lines) :-
    !,
    proof_lines(A, Level, LA),
    proof_lines(B, Level, LB),
    append(LA, LB, Lines).
proof_lines(derived(Goal, Proof), Level, [Line | Rest]) :-
    !,
    goal_label(Goal, Label),
    indent_line(Level, 'доказано правилом: ', Label, Line),
    Next is Level + 1,
    proof_lines(Proof, Next, Rest).
proof_lines(fact(Goal), Level, [Line]) :-
    !,
    goal_label(Goal, Label),
    indent_line(Level, 'факт базы знаний: ', Label, Line).
proof_lines(not_provable(Goal), Level, [Line]) :-
    !,
    goal_label(Goal, Label),
    indent_line(Level, 'не выполняется (отрицание по неудаче): ', Label, Line).
proof_lines(if_then(Condition, Proof), Level, [Line | Rest]) :-
    !,
    goal_label(Condition, Label),
    indent_line(Level, 'условие выполнено: ', Label, Line),
    Next is Level + 1,
    proof_lines(Proof, Next, Rest).
proof_lines(if_else(Condition, Proof), Level, [Line | Rest]) :-
    !,
    goal_label(Condition, Label),
    indent_line(Level, 'условие не выполнено, выбрана ветвь иначе: ', Label, Line),
    Next is Level + 1,
    proof_lines(Proof, Next, Rest).
proof_lines(all_hold(_, Action), Level, [Line]) :-
    !,
    goal_label(Action, Label),
    indent_line(Level, 'выполняется для всех случаев: ', Label, Line).
proof_lines(Other, Level, [Line]) :-
    goal_label(Other, Label),
    indent_line(Level, 'узел вывода: ', Label, Line).

indent_line(Level, Prefix, Label, Line) :-
    Spaces is Level * 2,
    length(Pad, Spaces),
    maplist(=(0' ), Pad),
    atom_codes(Indent, Pad),
    format(atom(Line), '~w~w~w', [Indent, Prefix, Label]).

% goal_label(+Цель, -Текст)
% Человекочитаемая запись цели. Там, где это возможно, технические
% идентификаторы заменяются наименованиями из базы знаний.
goal_label(Goal, Label) :-
    goal_phrase(Goal, Label),
    !.
goal_label(Goal, Label) :-
    format(atom(Label), '~p', [Goal]).

goal_phrase(can_cook(R), Label) :-
    recipe_name(R, Name),
    format(atom(Label), 'блюдо "~w" может быть приготовлено', [Name]).
goal_phrase(feasible(R), Label) :-
    recipe_name(R, Name),
    format(atom(Label), 'блюдо "~w" проходит все жесткие ограничения', [Name]).
goal_phrase(has_product(P, _), Label) :-
    product_name(P, Name),
    format(atom(Label), 'продукт "~w" есть в кладовой', [Name]).
goal_phrase(has_equipment(E), Label) :-
    equipment_name(E, Name),
    format(atom(Label), 'инвентарь "~w" доступен', [Name]).
goal_phrase(ingredient(R, P, Qty, Unit, Role), Label) :-
    recipe_name(R, RName),
    product_name(P, PName),
    unit_label(Unit, UnitName),
    role_label(Role, RoleName),
    format(atom(Label),
           'в состав "~w" входит ~w ~w ~w (~w)',
           [RName, Qty, UnitName, PName, RoleName]).
goal_phrase(forbidden_for_diet(P, D), Label) :-
    product_name(P, PName),
    diet_name(D, DName),
    format(atom(Label), 'продукт "~w" запрещен диетой "~w"', [PName, DName]).
goal_phrase(recipe_suits_diet(R, D), Label) :-
    recipe_name(R, RName),
    diet_name(D, DName),
    format(atom(Label), 'блюдо "~w" совместимо с диетой "~w"', [RName, DName]).
goal_phrase(product_category(P, C), Label) :-
    product_name(P, PName),
    category_name(C, CName),
    format(atom(Label), 'продукт "~w" относится к категории "~w"', [PName, CName]).
goal_phrase(is_subcategory(Sub, Super), Label) :-
    category_name(Sub, SubName),
    category_name(Super, SuperName),
    format(atom(Label), 'категория "~w" входит в "~w"', [SubName, SuperName]).
goal_phrase(skill_sufficient(R), Label) :-
    recipe_name(R, Name),
    format(atom(Label), 'уровня навыка достаточно для блюда "~w"', [Name]).
goal_phrase(time_fits(R), Label) :-
    recipe_name(R, Name),
    format(atom(Label), 'время приготовления "~w" укладывается в лимит', [Name]).
goal_phrase(equipment_ok(R), Label) :-
    recipe_name(R, Name),
    format(atom(Label), 'весь инвентарь для "~w" имеется', [Name]).
goal_phrase(allergen_safe(R), Label) :-
    recipe_name(R, Name),
    format(atom(Label), 'блюдо "~w" не содержит аллергенов пользователя', [Name]).
goal_phrase(diets_ok(R), Label) :-
    recipe_name(R, Name),
    format(atom(Label), 'блюдо "~w" совместимо со всеми диетами профиля', [Name]).
goal_phrase(missing_equipment(R, []), Label) :-
    recipe_name(R, Name),
    format(atom(Label), 'для блюда "~w" не хватает ничего из инвентаря', [Name]).
goal_phrase(missing_key_ingredients(R, []), Label) :-
    recipe_name(R, Name),
    format(atom(Label), 'все ключевые продукты для блюда "~w" доступны', [Name]).
goal_phrase(user_time_limit(Limit), Label) :-
    minutes_text(Limit, Text),
    format(atom(Label), 'пользователь задал лимит времени ~w', [Text]).
goal_phrase(user_skill(Skill), Label) :-
    skill_rank(Skill, Name, Rank),
    format(atom(Label), 'уровень навыка пользователя - ~w (ранг ~w)', [Name, Rank]).
goal_phrase(difficulty_rank(Difficulty, Rank), Label) :-
    difficulty_label(Difficulty, DLabel),
    format(atom(Label), 'сложность ~w соответствует рангу ~w', [DLabel, Rank]).
goal_phrase(recipe(_, Name, Cuisine, Time, _, Portions, Class), Label) :-
    minutes_text(Time, TimeText),
    portions_text(Portions, PortionsText),
    format(atom(Label),
           'факт о рецепте: "~w", кухня ~w, ~w, ~w, класс ~w',
           [Name, Cuisine, TimeText, PortionsText, Class]).
goal_phrase(substitution_for(_, P, S, Ratio, Quality), Label) :-
    product_name(P, PName),
    product_name(S, SName),
    quality_label(Quality, QLabel),
    format(atom(Label),
           'продукт "~w" заменяется на "~w" с коэффициентом ~w (~w)',
           [PName, SName, Ratio, QLabel]).

unit_label(g,    'г')      :- !.
unit_label(ml,   'мл')     :- !.
unit_label(pc,   'шт')     :- !.
unit_label(tsp,  'ч.л.')   :- !.
unit_label(tbsp, 'ст.л.')  :- !.
unit_label(U,    U).

role_label(key,      'ключевой ингредиент')      :- !.
role_label(optional, 'необязательный ингредиент'):- !.
role_label(spice,    'специя')                   :- !.
role_label(R,        R).

quality_label(full,       'равноценная замена')            :- !.
quality_label(good,       'хорошая замена')                :- !.
quality_label(acceptable, 'допустимая замена')             :- !.
quality_label(emergency,  'вынужденная замена')            :- !.
quality_label(Q,          Q).

% explain_goal(+Цель, -Строки)
% Точка входа первого уровня: доказать цель и вернуть трассу вывода.
explain_goal(Goal, Lines) :-
    solve(Goal, Proof),
    !,
    proof_lines(Proof, Lines).
explain_goal(Goal, [Line]) :-
    goal_label(Goal, Label),
    format(atom(Line), 'Цель не доказана: ~w', [Label]).

% =====================================================================
% 3. СОДЕРЖАТЕЛЬНОЕ ОБЪЯСНЕНИЕ РЕКОМЕНДАЦИИ
% =====================================================================

% explain_recommendation(+Рецепт, -Строки)
% Объяснение второго уровня: почему блюдо попало в рекомендации и
% на что следует обратить внимание при приготовлении. Строки
% формируются из составляющих интегральной оценки, плана замен,
% сезонных и вкусовых замечаний.
explain_recommendation(Recipe, Lines) :-
    recipe(Recipe, Name, _, Time, Difficulty, Portions, _),
    recipe_score(Recipe, Score, components(Cov, Flav, Seas, TimeF, SkillF, Pen)),
    recipe_kcal_per_portion(Recipe, Kcal),
    format(atom(L1), 'Блюдо "~w": итоговая оценка ~w из 100.', [Name, Score]),
    percent_text(Cov, CovText),
    format(atom(L2),
           'Обеспеченность продуктами из кладовой: ~w (вес 0,35).',
           [CovText]),
    percent_text(Flav, FlavText),
    format(atom(L3), 'Баланс вкусов: ~w (вес 0,20).', [FlavText]),
    percent_text(Seas, SeasText),
    format(atom(L4), 'Сезонность состава: ~w (вес 0,15).', [SeasText]),
    percent_text(TimeF, TimeText),
    minutes_text(Time, MinutesText),
    format(atom(L5),
           'Соответствие по времени: ~w, приготовление ~w (вес 0,15).',
           [TimeText, MinutesText]),
    percent_text(SkillF, SkillText),
    difficulty_label(Difficulty, DiffLabel),
    format(atom(L6),
           'Соответствие уровню навыка: ~w, сложность - ~w (вес 0,15).',
           [SkillText, DiffLabel]),
    portions_text(Portions, PortionsText),
    format(atom(L7), 'Выход: ~w, ~w ккал на порцию.', [PortionsText, Kcal]),
    penalty_lines(Pen, PenLines),
    substitution_lines(Recipe, SubLines),
    season_lines(Recipe, SeasonLines),
    flavor_lines(Recipe, FlavorLines),
    spice_lines(Recipe, SpiceLines),
    perishable_lines(Recipe, PerishLines),
    append([[L1, L2, L3, L4, L5, L6, L7],
            PenLines, SubLines, SeasonLines,
            FlavorLines, SpiceLines, PerishLines],
           Lines).

percent(Value, Percent) :-
    Percent is round(Value * 100).

% plural(+Число, +ФормаОдин, +ФормаДва, +ФормаПять, -Форма)
% Согласование существительного с числительным по правилам русского
% языка. Без него объяснения выглядят как "2 порций" и "83 процентов",
% а текст, который читает пользователь, должен быть грамотным:
% небрежность в формулировках подрывает доверие к заключениям системы
% не меньше, чем ошибка в самих правилах.
plural(Number, One, Few, Many, Form) :-
    Hundreds is abs(Number) mod 100,
    Units is abs(Number) mod 10,
    (   Hundreds >= 11, Hundreds =< 14
    ->  Form = Many
    ;   Units =:= 1
    ->  Form = One
    ;   Units >= 2, Units =< 4
    ->  Form = Few
    ;   Form = Many
    ).

% percent_text(+Доля, -Текст) - доля в процентах с согласованием.
percent_text(Value, Text) :-
    percent(Value, Percent),
    plural(Percent, 'процент', 'процента', 'процентов', Word),
    format(atom(Text), '~w ~w', [Percent, Word]).

minutes_text(Minutes, Text) :-
    plural(Minutes, 'минута', 'минуты', 'минут', Word),
    format(atom(Text), '~w ~w', [Minutes, Word]).

portions_text(Portions, Text) :-
    plural(Portions, 'порция', 'порции', 'порций', Word),
    format(atom(Text), '~w ~w', [Portions, Word]).

difficulty_label(easy,     'простая')  :- !.
difficulty_label(medium,   'средняя')  :- !.
difficulty_label(advanced, 'высокая')  :- !.
difficulty_label(D,        D).

penalty_lines(Pen, []) :-
    Pen =< 0.0001,
    !.
penalty_lines(Pen, [Line]) :-
    percent_text(Pen, Text),
    format(atom(Line),
           'Из оценки вычтено ~w за замены продуктов и конфликты совместимости.',
           [Text]).

substitution_lines(Recipe, Lines) :-
    substitution_plan(Recipe, Plan),
    (   Plan == []
    ->  Lines = []
    ;   findall(Line,
                ( member(sub(Product, Sub, Ratio, Quality), Plan),
                  product_name(Product, PName),
                  product_name(Sub, SName),
                  quality_label(Quality, QLabel),
                  format(atom(Line),
                         'Замена: вместо "~w" взять "~w", количество умножить на ~w (~w).',
                         [PName, SName, Ratio, QLabel]) ),
                Lines)
    ).

season_lines(Recipe, Lines) :-
    out_of_season_products(Recipe, Out),
    (   Out == []
    ->  Lines = []
    ;   current_season(Season),
        season_name(Season, SeasonName),
        findall(N, ( member(P, Out), product_name(P, N) ), Names),
        atomic_list_concat(Names, ', ', NamesText),
        format(atom(Line),
               'Вне сезона (сейчас ~w): ~w. Вкус и цена могут отличаться от ожидаемых.',
               [SeasonName, NamesText]),
        Lines = [Line]
    ).

flavor_lines(Recipe, Lines) :-
    flavor_balance(Recipe, _, Diagnosis),
    flavor_diagnosis_lines(Recipe, Diagnosis, Lines).

flavor_diagnosis_lines(_, balanced, ['Вкусовой профиль сбалансирован, корректировка не требуется.']) :- !.
flavor_diagnosis_lines(_, flat, ['Вкусовая палитра бедная: блюду не хватает выраженных вкусов.']) :- !.
flavor_diagnosis_lines(Recipe, dominated(Taste), [Line | AdviceLines]) :-
    taste_label(Taste, TasteName),
    format(atom(Line),
           'В блюде доминирует ~w вкус - стоит уравновесить его.',
           [TasteName]),
    (   once(balance_advice(Recipe, advice(_, Counter, Product)))
    ->  taste_label(Counter, CounterName),
        product_name(Product, PName),
        format(atom(Advice),
               'Рекомендация: добавить ~w вкус, например продукт "~w".',
               [CounterName, PName]),
        AdviceLines = [Advice]
    ;   AdviceLines = []
    ).

taste_label(sweet,  'сладкий') :- !.
taste_label(sour,   'кислый')  :- !.
taste_label(salty,  'соленый') :- !.
taste_label(bitter, 'горький') :- !.
taste_label(umami,  'умами')   :- !.
taste_label(spicy,  'острый')  :- !.
taste_label(T,      T).

spice_lines(Recipe, Lines) :-
    missing_spices(Recipe, Missing),
    (   Missing == []
    ->  Lines = []
    ;   findall(N, ( member(P, Missing), product_name(P, N) ), Names),
        atomic_list_concat(Names, ', ', NamesText),
        format(atom(Line),
               'Нет специй: ~w. Приготовить блюдо можно, но вкус будет беднее.',
               [NamesText]),
        Lines = [Line]
    ).

perishable_lines(Recipe, Lines) :-
    (   setof(P,
              Q^U^R^( ingredient(Recipe, P, Q, U, R),
                      has_product(P, _),
                      perishable(P) ),
              List)
    ->  findall(N, ( member(P, List), product_name(P, N) ), Names),
        atomic_list_concat(Names, ', ', NamesText),
        format(atom(Line),
               'Блюдо позволяет израсходовать скоропортящиеся продукты: ~w.',
               [NamesText]),
        Lines = [Line]
    ;   Lines = []
    ).

% =====================================================================
% 4. ОБЪЯСНЕНИЕ ОТКАЗА
% =====================================================================

% explain_rejection(+Рецепт, -Строки)
% Почему блюдо не попало в рекомендации. Перечисляются ВСЕ нарушенные
% жесткие ограничения, а не только первое: пользователю важно знать
% полную картину, иначе устранение одной причины не даст результата
% и система будет выглядеть непредсказуемой.
explain_rejection(Recipe, Lines) :-
    recipe_name(Recipe, Name),
    format(atom(Header), 'Блюдо "~w" не рекомендовано по следующим причинам:', [Name]),
    findall(Line,
            ( rejected(Recipe, Reason),
              reason_text(Reason, Line) ),
            Reasons0),
    sort(Reasons0, Reasons),
    (   Reasons == []
    ->  Lines = [Header, 'Жестких ограничений не нарушено, блюдо доступно.']
    ;   Lines = [Header | Reasons]
    ).

% reason_text(+Причина, -Текст)
reason_text(allergen(Allergen, Product), Text) :-
    allergen(Allergen, AName),
    product_name(Product, PName),
    format(atom(Text),
           'Содержит аллерген "~w" в составе продукта "~w". Замена не предлагается из соображений безопасности.',
           [AName, PName]).
reason_text(diet(Diet, Product), Text) :-
    diet_name(Diet, DName),
    product_name(Product, PName),
    (   diet_restriction(Diet, Product, category(Cat)),
        category_name(Cat, CatName)
    ->  format(atom(Text),
               'Диета "~w" запрещает продукт "~w" как представителя категории "~w".',
               [DName, PName, CatName])
    ;   format(atom(Text),
               'Диета "~w" прямо запрещает продукт "~w".',
               [DName, PName])
    ).
reason_text(diet_kcal(Diet, Kcal, Max), Text) :-
    diet_name(Diet, DName),
    format(atom(Text),
           'Калорийность ~w ккал на порцию превышает лимит диеты "~w" в ~w ккал.',
           [Kcal, DName, Max]).
reason_text(time(Time, Limit), Text) :-
    minutes_text(Time, TimeText),
    minutes_text(Limit, LimitText),
    format(atom(Text),
           'Время приготовления ~w превышает заданный лимит ~w.',
           [TimeText, LimitText]).
reason_text(skill(Difficulty, Skill), Text) :-
    difficulty_label(Difficulty, DLabel),
    skill_rank(Skill, SLabel, _),
    format(atom(Text),
           'Сложность блюда (~w) выше уровня навыка пользователя (~w).',
           [DLabel, SLabel]).
reason_text(equipment(Missing), Text) :-
    findall(N, ( member(E, Missing), equipment_name(E, N) ), Names),
    atomic_list_concat(Names, ', ', NamesText),
    format(atom(Text), 'Не хватает кухонного инвентаря: ~w.', [NamesText]).
reason_text(disliked(Product), Text) :-
    product_name(Product, PName),
    format(atom(Text),
           'Содержит нелюбимый продукт "~w", замену подобрать не удалось.',
           [PName]).
reason_text(ingredients(Missing), Text) :-
    findall(N, ( member(P, Missing), product_name(P, N) ), Names),
    atomic_list_concat(Names, ', ', NamesText),
    format(atom(Text),
           'Не хватает ключевых продуктов, и замену для них подобрать нельзя: ~w.',
           [NamesText]).

% =====================================================================
% 5. ОТВЕТ НА ВОПРОС "ЧТО КУПИТЬ"
% =====================================================================

% explain_shopping(+Рецепт, +Порции, -Строки)
% Пояснение к списку покупок с указанием пересчитанных количеств.
explain_shopping(Recipe, Portions, Lines) :-
    recipe_name(Recipe, Name),
    shopping_list(Recipe, Portions, List),
    portions_text(Portions, PortionsText),
    format(atom(Header),
           'Для приготовления "~w" на ~w нужно купить:',
           [Name, PortionsText]),
    (   List == []
    ->  Lines = [Header, 'Все необходимое уже есть в кладовой.']
    ;   findall(Line,
                ( member(buy(Product, Qty, Unit), List),
                  product_name(Product, PName),
                  unit_label(Unit, UnitName),
                  format(atom(Line), '  ~w - ~w ~w', [PName, Qty, UnitName]) ),
                ItemLines),
        Lines = [Header | ItemLines]
    ).
