% =====================================================================
% main.pl
% Вариант 30. Система рецептов и кулинарных рекомендаций
%
% Назначение файла: загрузчик базы знаний и программный интерфейс
% системы. Это единственная точка входа: и консольный интерфейс
% на Prolog, и Python-слой через PySWIP загружают именно этот файл.
%
% Порядок загрузки значим только для директив (dynamic, discontiguous),
% но не для самих правил: обращение к предикату разрешается в момент
% вызова, поэтому rules_core.pl может ссылаться на substitution_safe/3
% из rules_advanced.pl, загружаемого позже.
%
% Запуск в SWI-Prolog:
%   swipl kb/main.pl
%   ?- help.
%   ?- demo.
%   ?- menu.
% =====================================================================
:- encoding(utf8).

% ---------------------------------------------------------------------
% ЗАГРУЗКА КОМПОНЕНТОВ БАЗЫ ЗНАНИЙ
% Пути задаются относительно каталога этого файла, поэтому система
% запускается из любого текущего каталога.
% ---------------------------------------------------------------------
:- prolog_load_context(directory, Dir),
   atom_concat(Dir, '/facts_products.pl', F1),
   atom_concat(Dir, '/facts_recipes.pl',  F2),
   atom_concat(Dir, '/facts_diets.pl',    F3),
   atom_concat(Dir, '/user_profile.pl',   F4),
   atom_concat(Dir, '/rules_core.pl',     F5),
   atom_concat(Dir, '/rules_advanced.pl', F6),
   atom_concat(Dir, '/frames.pl',         F7),
   atom_concat(Dir, '/explain.pl',        F8),
   atom_concat(Dir, '/forward.pl',        F9),
   atom_concat(Dir, '/json_api.pl',       F10),
   ensure_loaded([F1, F2, F3, F4, F5, F6, F7, F8, F9, F10]).

% ---------------------------------------------------------------------
% СТАТИСТИКА БАЗЫ ЗНАНИЙ
% kb_statistics(-Список) - количественные характеристики базы знаний,
% используются в экспериментальной части пояснительной записки.
% ---------------------------------------------------------------------
kb_statistics([ categories-Categories,
                products-Products,
                recipes-Recipes,
                ingredients-Ingredients,
                steps-Steps,
                equipment-Equipment,
                diets-Diets,
                substitutions-Substitutions,
                incompatibilities-Incompatibilities,
                flavors-Flavors,
                frames-Frames,
                productions-Productions ]) :-
    aggregate_all(count, category(_, _, _),          Categories),
    aggregate_all(count, product(_, _, _, _, _, _),  Products),
    aggregate_all(count, recipe(_, _, _, _, _, _, _),Recipes),
    aggregate_all(count, ingredient(_, _, _, _, _),  Ingredients),
    aggregate_all(count, step(_, _, _, _),           Steps),
    aggregate_all(count, equipment(_, _, _),         Equipment),
    aggregate_all(count, diet(_, _, _),              Diets),
    aggregate_all(count, substitute(_, _, _, _, _),  Substitutions),
    aggregate_all(count, incompatible(_, _, _),      Incompatibilities),
    aggregate_all(count, flavor(_, _, _),            Flavors),
    aggregate_all(count, frame(_, _),                Frames),
    aggregate_all(count, production(_, _, _, _),     Productions).

% ---------------------------------------------------------------------
% ПЕЧАТЬ СПРАВКИ
% ---------------------------------------------------------------------
help :-
    nl,
    writeln('====================================================================='),
    writeln(' Система рецептов и кулинарных рекомендаций. Вариант 30'),
    writeln(' Курсовая работа по дисциплине "Языки инженерии знаний"'),
    writeln('====================================================================='),
    nl,
    writeln('НАСТРОЙКА ПРОФИЛЯ'),
    writeln('  default_profile.                      - загрузить профиль по умолчанию'),
    writeln('  reset_profile.                        - очистить профиль'),
    writeln('  set_pantry([potato-500, egg-6]).      - задать кладовую'),
    writeln('  add_pantry_item(salmon, 400).         - добавить продукт'),
    writeln('  remove_pantry_item(milk).             - убрать продукт'),
    writeln('  set_equipment([stove, pan, oven]).    - задать инвентарь'),
    writeln('  set_diets([vegan, gluten_free]).      - задать диеты'),
    writeln('  set_allergens([nuts]).                - задать аллергены'),
    writeln('  set_skill(novice).                    - задать уровень навыка'),
    writeln('  set_time_limit(30).                   - лимит времени, мин'),
    writeln('  set_portions(4).                      - требуемое число порций'),
    writeln('  set_disliked([eggplant]).             - нелюбимые продукты'),
    writeln('  set_season(winter).                   - зафиксировать сезон'),
    nl,
    writeln('ОБРАТНЫЙ ВЫВОД (от цели к фактам)'),
    writeln('  can_cook(X).                          - что можно приготовить'),
    writeln('  can_cook_with_substitutions(X, Plan). - что можно с заменами'),
    writeln('  nearly_cookable(X, Missing, N).       - почти доступные блюда'),
    writeln('  recipe_suits_diet(X, vegan).          - совместимость с диетой'),
    writeln('  rejection_reason(borsch, Reason).     - причина отказа'),
    writeln('  top_recommendations(5, List).         - рейтинг рекомендаций'),
    writeln('  recipe_score(borsch, S, Components).  - оценка рецепта'),
    nl,
    writeln('ПРЯМОЙ ВЫВОД (от фактов к заключениям)'),
    writeln('  forward_chain(Cycles, Facts).         - прогнать продукционный вывод'),
    writeln('  fc_report(Lines).                     - отчет о выводе'),
    writeln('  fc_trace(Trace).                      - трасса вывода'),
    writeln('  fc_why(best_choice(borsch), Lines).   - почему выведен факт'),
    nl,
    writeln('СЛОЖНЫЕ АСПЕКТЫ ПРЕДМЕТНОЙ ОБЛАСТИ'),
    writeln('  substitution_plan(borsch, Plan).      - план замен продуктов'),
    writeln('  scale_recipe(borsch, 10, Items).      - масштабирование рецепта'),
    writeln('  shopping_list(borsch, 6, List).       - список покупок'),
    writeln('  flavor_balance(borsch, S, Diagnosis). - баланс вкусов'),
    writeln('  seasonal_score(borsch, S).            - сезонность состава'),
    writeln('  recipe_conflicts(borsch, C).          - совместимость внутри блюда'),
    writeln('  menu_conflicts([borsch, olivier], C). - совместимость меню'),
    nl,
    writeln('ФРЕЙМОВАЯ МОДЕЛЬ'),
    writeln('  describe_instance(borsch, D).         - фреймовое описание блюда'),
    writeln('  slot_value(borsch, serve_temp, V).    - значение слота'),
    writeln('  frame_tree(T).                        - иерархия фреймов'),
    nl,
    writeln('ОБЪЯСНЕНИЯ'),
    writeln('  explain_goal(can_cook(borsch), L).    - дерево доказательства'),
    writeln('  explain_recommendation(borsch, L).    - почему рекомендовано'),
    writeln('  explain_rejection(borsch, L).         - почему отклонено'),
    writeln('  explain_shopping(borsch, 6, L).       - пояснение к покупкам'),
    nl,
    writeln('ВЫВОД РЕЗУЛЬТАТОВ НА ЭКРАН'),
    writeln('  show_recommendations(5).              - рейтинг с пояснениями'),
    writeln('  show_lines(Lines).                    - печать списка строк'),
    writeln('  show_statistics.                      - статистика базы знаний'),
    writeln('  menu.                                 - интерактивное меню'),
    writeln('  demo.                                 - демонстрационный сценарий'),
    nl.

% ---------------------------------------------------------------------
% ПЕЧАТЬ РЕЗУЛЬТАТОВ
% ---------------------------------------------------------------------

% show_lines(+Строки) - печать списка строк по одной на строку.
show_lines(Lines) :-
    forall(member(Line, Lines), writeln(Line)).

show_statistics :-
    kb_statistics(Stats),
    nl,
    writeln('--- Статистика базы знаний ---'),
    forall(member(Key-Value, Stats),
           ( stat_label(Key, Label),
             format('  ~w~t~34|~w~n', [Label, Value]) )),
    nl.

stat_label(categories,        'Категорий продуктов')      :- !.
stat_label(products,          'Продуктов')                :- !.
stat_label(recipes,           'Рецептов')                 :- !.
stat_label(ingredients,       'Записей о ингредиентах')   :- !.
stat_label(steps,             'Технологических шагов')    :- !.
stat_label(equipment,         'Видов инвентаря')          :- !.
stat_label(diets,             'Диет')                     :- !.
stat_label(substitutions,     'Правил замены продуктов')  :- !.
stat_label(incompatibilities, 'Пар несовместимости')      :- !.
stat_label(flavors,           'Вкусовых характеристик')   :- !.
stat_label(frames,            'Фреймов')                  :- !.
stat_label(productions,       'Продукционных правил')     :- !.
stat_label(K,                 K).

% show_recommendations(+N) - рейтинг рекомендаций с пояснениями.
show_recommendations(N) :-
    top_recommendations(N, Top),
    nl,
    (   Top == []
    ->  writeln('Из имеющихся продуктов приготовить нечего без замен.'),
        show_alternatives
    ;   writeln('--- Рекомендованные блюда ---'),
        forall(nth1(Position, Top, Score-Recipe),
               show_recommendation_item(Position, Score, Recipe))
    ),
    nl.

show_recommendation_item(Position, Score, Recipe) :-
    recipe_name(Recipe, Name),
    nl,
    format('~w. ~w (оценка ~w)~n', [Position, Name, Score]),
    explain_recommendation(Recipe, Lines),
    forall(member(Line, Lines), format('   ~w~n', [Line])).

% show_alternatives - что показать, когда готовить нечего.
show_alternatives :-
    findall(R-Plan, can_cook_with_substitutions(R, Plan), WithSubs),
    (   WithSubs == []
    ->  true
    ;   nl,
        writeln('Доступно при замене продуктов:'),
        forall(member(R-_, WithSubs),
               ( recipe_name(R, Name),
                 format('  - ~w~n', [Name]) ))
    ),
    findall(R2-Missing, nearly_cookable(R2, Missing, _), Nearly),
    (   Nearly == []
    ->  true
    ;   nl,
        writeln('Почти доступно, не хватает немного:'),
        forall(member(R2-Missing, Nearly),
               ( recipe_name(R2, Name2),
                 findall(PN, ( member(P, Missing), product_name(P, PN) ), Names),
                 atomic_list_concat(Names, ', ', NamesText),
                 format('  - ~w (купить: ~w)~n', [Name2, NamesText]) ))
    ).

% show_forward_chain - прямой вывод с печатью отчета и трассы.
show_forward_chain :-
    forward_chain(Cycles, FactCount),
    nl,
    format('Прямой вывод завершен: итераций ~w, выведено фактов ~w.~n',
           [Cycles, FactCount]),
    nl,
    writeln('--- Заключения ---'),
    fc_report(Lines),
    (   Lines == []
    ->  writeln('  содержательных заключений не выведено')
    ;   forall(member(Line, Lines), format('  - ~w~n', [Line]))
    ),
    nl.

% show_frame(+Экземпляр) - фреймовое описание объекта.
show_frame(Instance) :-
    (   describe_instance(Instance, Description)
    ->  nl,
        format('--- Фреймовое описание: ~w ---~n', [Instance]),
        forall(member(slot(Slot, Value, Origin), Description),
               ( origin_label(Origin, OriginLabel),
                 shorten_value(Value, Shown),
                 format('  ~w~t~20|= ~w~t~52|(~w)~n', [Slot, Shown, OriginLabel]) )),
        nl
    ;   format('Объект ~w не является экземпляром ни одного фрейма.~n', [Instance])
    ).

% shorten_value(+Значение, -Текст)
% Укоротить длинное значение слота. Без этого значения списочных
% слотов (состав, шаги) выходят за отведенную колонку, и столбец
% с источником значения сливается с самим значением.
shorten_value(Value, Shown) :-
    format(atom(Text), '~w', [Value]),
    atom_length(Text, Length),
    (   Length =< 28
    ->  Shown = Text
    ;   sub_atom(Text, 0, 25, _, Head),
        atom_concat(Head, '...', Shown)
    ).

origin_label(override,            'переопределено на экземпляре') :- !.
origin_label(inherited(Owner),    Label) :-
    !,
    format(atom(Label), 'унаследовано от ~w', [Owner]).
origin_label(default(Owner),      Label) :-
    !,
    format(atom(Label), 'значение по умолчанию ~w', [Owner]).
origin_label(computed(_, Demon),  Label) :-
    !,
    format(atom(Label), 'вычислено демоном ~w', [Demon]).
origin_label(O, O).

% ---------------------------------------------------------------------
% ДЕМОНСТРАЦИОННЫЙ СЦЕНАРИЙ
% ---------------------------------------------------------------------
demo :-
    writeln(''),
    writeln('====================================================================='),
    writeln(' ДЕМОНСТРАЦИОННЫЙ СЦЕНАРИЙ'),
    writeln('====================================================================='),
    default_profile,
    set_season(autumn),
    show_statistics,
    writeln('Профиль: кладовая по умолчанию, навык "любитель", лимит 90 минут,'),
    writeln('диет и аллергий нет, сезон зафиксирован как осень.'),
    show_recommendations(3),
    show_forward_chain,
    writeln('--- Дерево доказательства для цели can_cook(olivier) ---'),
    explain_goal(can_cook(olivier), ProofLines),
    show_lines(ProofLines),
    nl,
    writeln('--- Масштабирование борща с 6 до 12 порций ---'),
    scale_recipe(borsch, 12, Items),
    forall(member(item(P, Qty, Unit, Role), Items),
           ( product_name(P, PName),
             unit_label(Unit, UnitName),
             role_label(Role, RoleName),
             format('  ~w~t~26|~w ~w~t~38|(~w)~n', [PName, Qty, UnitName, RoleName]) )),
    nl,
    writeln('--- Фреймовое описание блюда "Винегрет" ---'),
    show_frame(vinaigrette),
    writeln('--- Проверка диетического ограничения ---'),
    set_diets([vegan]),
    explain_rejection(borsch, RejectLines),
    show_lines(RejectLines),
    set_diets([]),
    nl,
    writeln('Демонстрация завершена. Полный перечень запросов - help.'),
    nl.

% ---------------------------------------------------------------------
% ИНТЕРАКТИВНОЕ КОНСОЛЬНОЕ МЕНЮ НА PROLOG
% Основной пользовательский интерфейс системы реализован на Python
% (см. src/cli.py и src/gui.py). Меню ниже нужно для работы с базой
% знаний непосредственно в среде SWI-Prolog - при отладке правил
% и при демонстрации работы логического ядра без слоя интеграции.
% ---------------------------------------------------------------------
menu :-
    repeat,
    nl,
    writeln('--------------------------------------------'),
    writeln(' 1 - загрузить профиль по умолчанию'),
    writeln(' 2 - показать рекомендации'),
    writeln(' 3 - прямой вывод и заключения'),
    writeln(' 4 - объяснить отказ по блюду'),
    writeln(' 5 - список покупок по блюду'),
    writeln(' 6 - фреймовое описание блюда'),
    writeln(' 7 - статистика базы знаний'),
    writeln(' 0 - выход'),
    writeln('--------------------------------------------'),
    write('Выбор: '),
    read_term(Choice, []),
    menu_action(Choice),
    Choice == 0,
    !.

menu_action(1) :-
    !,
    default_profile,
    writeln('Профиль по умолчанию загружен.').
menu_action(2) :-
    !,
    show_recommendations(5).
menu_action(3) :-
    !,
    show_forward_chain.
menu_action(4) :-
    !,
    write('Идентификатор блюда (например borsch): '),
    read_term(Recipe, []),
    (   recipe(Recipe, _, _, _, _, _, _)
    ->  explain_rejection(Recipe, Lines),
        show_lines(Lines)
    ;   writeln('Такого блюда в базе знаний нет.')
    ).
menu_action(5) :-
    !,
    write('Идентификатор блюда: '),
    read_term(Recipe, []),
    write('Число порций: '),
    read_term(Portions, []),
    (   recipe(Recipe, _, _, _, _, _, _),
        integer(Portions),
        Portions > 0
    ->  explain_shopping(Recipe, Portions, Lines),
        show_lines(Lines)
    ;   writeln('Некорректные данные запроса.')
    ).
menu_action(6) :-
    !,
    write('Идентификатор блюда или продукта: '),
    read_term(Instance, []),
    show_frame(Instance).
menu_action(7) :-
    !,
    show_statistics.
menu_action(0) :-
    !,
    writeln('Работа завершена.').
menu_action(_) :-
    writeln('Неизвестная команда.').

% ---------------------------------------------------------------------
% ПРИВЕТСТВИЕ ПРИ ЗАГРУЗКЕ
% Приветствие подавляется, если перед загрузкой объявлен факт
% kb_quiet/0. Это нужно слою интеграции: Python читает результаты
% запросов из того же стандартного потока, и посторонние строки
% в нем мешают разбору.
% ---------------------------------------------------------------------
:- dynamic kb_quiet/0.

:- initialization(greeting).

greeting :-
    kb_quiet,
    !.
greeting :-
    nl,
    writeln('База знаний "Система рецептов и кулинарных рекомендаций" загружена.'),
    writeln('Вариант 30. Введите help. для получения списка команд.'),
    nl.
