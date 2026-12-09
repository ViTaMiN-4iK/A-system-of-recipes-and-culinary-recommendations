% =====================================================================
% forward.pl
% Вариант 30. Система рецептов и кулинарных рекомендаций
%
% Назначение файла: механизм ПРЯМОГО (продукционного) вывода.
%
% Prolog по своей природе реализует обратный вывод: он начинает
% с цели и ищет факты, ее подтверждающие. Такой режим отвечает на
% вопрос "можно ли приготовить борщ". Но у системы есть и второй
% режим работы, вопрос в котором ставится иначе: "вот моя кладовая,
% что из нее следует". Здесь цель заранее неизвестна, и обратный
% вывод неприменим - нужен прямой вывод от фактов к заключениям.
%
% Прямой вывод реализован как классическая продукционная система:
% правила вида "ЕСЛИ условия ТО заключение" применяются к рабочей
% памяти циклически, до достижения неподвижной точки, когда очередная
% итерация не порождает ни одного нового факта.
%
% Существенно, что часть правил опирается на заключения других правил
% (p5 использует результат p1 и p2, p11 - результат p5 и p8). Поэтому
% однократный проход по правилам недостаточен, и цикл до неподвижной
% точки здесь не формальность, а необходимость.
% =====================================================================
:- encoding(utf8).

% ---------------------------------------------------------------------
% РАБОЧАЯ ПАМЯТЬ
% wm(Факт)              - выведенный факт
% wm_origin(Факт, Правило) - правило, впервые выведшее факт
% wm_cycle(Факт, Номер) - номер итерации, на которой факт выведен
%
% Хранение источника и номера итерации превращает рабочую память
% в готовую трассу прямого вывода: по ней видно не только ЧТО
% выведено, но и КАКИМ правилом и НА КАКОМ шаге.
% ---------------------------------------------------------------------
:- dynamic wm/1.
:- dynamic wm_origin/2.
:- dynamic wm_cycle/2.

% =====================================================================
% ПРОДУКЦИОННЫЕ ПРАВИЛА
% production(Ид, Описание, УсловияСписком, Заключение)
% =====================================================================

production(p1,
           'Скоропортящийся продукт из кладовой нужно использовать первым',
           [ has_product(Product, _),
             perishable(Product) ],
           use_first(Product)).

production(p2,
           'Блюдо, для которого есть все ключевые продукты, доступно к приготовлению',
           [ can_cook(Recipe) ],
           available(Recipe)).

production(p3,
           'Блюдо доступно с заменой части продуктов',
           [ can_cook_with_substitutions(Recipe, _) ],
           available_with_substitution(Recipe)).

production(p4,
           'Блюдо, до которого не хватает одного продукта, считается почти доступным',
           [ nearly_cookable(Recipe, [Product], 1) ],
           one_step_away(Recipe, Product)).

production(p5,
           'Доступное блюдо с скоропортящимся продуктом получает приоритет',
           [ wm(use_first(Product)),
             wm(available(Recipe)),
             ingredient(Recipe, Product, _, _, Role),
             Role \== optional ],
           priority_recipe(Recipe, Product)).

production(p6,
           'Два доступных и совместимых блюда разных классов образуют меню',
           [ wm(available(First)),
             recipe(First, _, _, _, _, _, soup),
             wm(available(Second)),
             recipe(Second, _, _, _, _, _, salad),
             menu_conflicts([First, Second], []) ],
           menu_pair(First, Second)).

production(p7,
           'Продукт, которого не хватает нескольким блюдам, попадает в приоритет покупок',
           [ wm(one_step_away(_, Product)),
             aggregate_all(count, wm(one_step_away(_, Product)), Count),
             Count >= 2 ],
           shopping_priority(Product, Count)).

production(p8,
           'Доступное блюдо из преимущественно сезонных продуктов - сезонный выбор',
           [ wm(available(Recipe)),
             seasonal_score(Recipe, Score),
             Score >= 0.8 ],
           seasonal_pick(Recipe)).

production(p9,
           'У доступного блюда с доминирующим вкусом нужно скорректировать баланс',
           [ wm(available(Recipe)),
             flavor_balance(Recipe, _, dominated(Taste)) ],
           needs_balance(Recipe, Taste)).

production(p10,
           'Покупка приоритетного продукта открывает конкретное блюдо',
           [ wm(one_step_away(Recipe, Product)),
             wm(shopping_priority(Product, _)) ],
           worth_buying(Recipe, Product)).

production(p11,
           'Приоритетное и одновременно сезонное блюдо - лучший выбор на сегодня',
           [ wm(priority_recipe(Recipe, _)),
             wm(seasonal_pick(Recipe)) ],
           best_choice(Recipe)).

production(p12,
           'Если доступных блюд нет вовсе, система переходит к режиму подбора замен',
           [ \+ wm(available(_)),
             wm(available_with_substitution(_)) ],
           mode(substitution_search)).

% =====================================================================
% МАШИНА ПРЯМОГО ВЫВОДА
% =====================================================================

% hold(+УсловияСписком)
% Проверка конъюнкции условий продукции. Условия вычисляются слева
% направо, что позволяет сначала связать переменную, а затем
% использовать ее в агрегирующем условии (как в правиле p7).
hold([]).
hold([Condition | Rest]) :-
    call(Condition),
    hold(Rest).

% forward_chain(-ЧислоИтераций, -ЧислоВыведенныхФактов)
% Полный прогон прямого вывода с нуля. Рабочая память очищается:
% прямой вывод всегда выполняется от текущего состояния профиля,
% иначе в выдачу попали бы заключения, выведенные для предыдущего
% состояния кладовой.
forward_chain(Cycles, FactCount) :-
    retractall(wm(_)),
    retractall(wm_origin(_, _)),
    retractall(wm_cycle(_, _)),
    fc_loop(1, Cycles),
    aggregate_all(count, wm(_), FactCount).

forward_chain :-
    forward_chain(_, _).

% fc_loop(+НомерИтерации, -ВсегоИтераций)
% Одна итерация: собрать все заключения, выводимые из текущей рабочей
% памяти, затем добавить новые. Сбор ДО добавления принципиален - это
% семантика синхронного применения правил, при которой результат не
% зависит от порядка перечисления продукций в файле.
%
% Цикл завершается всегда: множество фактов конечно (оно ограничено
% числом рецептов, продуктов и вкусов), а каждая итерация либо
% добавляет хотя бы один новый факт, либо останавливает вывод.
fc_loop(Cycle, Total) :-
    findall(Id-Fact,
            ( production(Id, _, Conditions, Fact),
              hold(Conditions),
              \+ wm(Fact) ),
            Candidates),
    sort(Candidates, New),
    (   New == []
    ->  Total is Cycle - 1
    ;   forall(member(Id-Fact, New), remember(Fact, Id, Cycle)),
        Next is Cycle + 1,
        fc_loop(Next, Total)
    ).

% remember(+Факт, +Правило, +Итерация)
% Запись факта в рабочую память. Повторная запись игнорируется:
% один и тот же факт может быть выведен несколькими правилами,
% но в памяти он должен остаться один, с указанием того правила,
% которое вывело его первым.
remember(Fact, Id, Cycle) :-
    (   wm(Fact)
    ->  true
    ;   assertz(wm(Fact)),
        assertz(wm_origin(Fact, Id)),
        assertz(wm_cycle(Fact, Cycle))
    ).

% =====================================================================
% ДОСТУП К РЕЗУЛЬТАТАМ ПРЯМОГО ВЫВОДА
% =====================================================================

% fc_facts(-Список) - вся рабочая память.
fc_facts(Facts) :-
    findall(Fact, wm(Fact), Facts).

% fc_facts_of(+ИмяПредиката, -Список)
% Выведенные факты заданного вида, например fc_facts_of(best_choice, L).
fc_facts_of(Name, Facts) :-
    findall(Fact,
            ( wm(Fact),
              functor(Fact, Name, _) ),
            Facts).

% fc_trace(-Трасса)
% Трасса прямого вывода: список элементов
% step(Итерация, Правило, Факт), упорядоченный по номеру итерации.
fc_trace(Trace) :-
    findall(Cycle-step(Cycle, Id, Fact),
            ( wm_cycle(Fact, Cycle),
              wm_origin(Fact, Id) ),
            Pairs),
    keysort(Pairs, Sorted),
    pairs_values(Sorted, Trace).

% fc_why(+Факт, -Строки)
% Объяснение выведенного факта: каким правилом и на какой итерации
% он получен, плюс словесная формулировка самого правила.
fc_why(Fact, Lines) :-
    (   wm_origin(Fact, Id),
        wm_cycle(Fact, Cycle),
        production(Id, Description, _, _)
    ->  fact_text(Fact, FactText),
        format(atom(L1), 'Факт: ~w', [FactText]),
        format(atom(L2), 'Выведен правилом ~w на итерации ~w.', [Id, Cycle]),
        format(atom(L3), 'Формулировка правила: ~w.', [Description]),
        Lines = [L1, L2, L3]
    ;   Lines = ['Такой факт в рабочей памяти отсутствует.']
    ).

% fc_report(-Строки)
% Отчет о результатах прямого вывода на естественном языке.
% Выводятся только содержательные для пользователя заключения;
% промежуточные факты вроде use_first/1 в отчет не попадают,
% но остаются доступны через fc_facts/1 и fc_trace/1.
fc_report(Lines) :-
    findall(Line,
            ( wm(Fact),
              reportable(Fact),
              fact_text(Fact, Line) ),
            Lines0),
    sort(Lines0, Lines).

reportable(best_choice(_)).
reportable(priority_recipe(_, _)).
reportable(seasonal_pick(_)).
reportable(menu_pair(_, _)).
reportable(shopping_priority(_, _)).
reportable(worth_buying(_, _)).
reportable(needs_balance(_, _)).
reportable(mode(_)).

% fact_text(+Факт, -Текст)
% Словесная формулировка выведенного факта. Обертка через once/1
% обязательна: последнее предложение fact_text_/2 - универсальное,
% и без отсечения findall/3 собрал бы для каждого факта две строки,
% осмысленную и техническую.
fact_text(Fact, Text) :-
    once(fact_text_(Fact, Text)).

fact_text_(use_first(Product), Text) :-
    product_name(Product, Name),
    format(atom(Text), 'продукт "~w" скоро испортится, использовать первым', [Name]).
fact_text_(available(Recipe), Text) :-
    recipe_name(Recipe, Name),
    format(atom(Text), 'блюдо "~w" доступно к приготовлению', [Name]).
fact_text_(available_with_substitution(Recipe), Text) :-
    recipe_name(Recipe, Name),
    format(atom(Text), 'блюдо "~w" доступно при замене части продуктов', [Name]).
fact_text_(one_step_away(Recipe, Product), Text) :-
    recipe_name(Recipe, RName),
    product_name(Product, PName),
    format(atom(Text), 'до блюда "~w" не хватает только продукта "~w"', [RName, PName]).
fact_text_(priority_recipe(Recipe, Product), Text) :-
    recipe_name(Recipe, RName),
    product_name(Product, PName),
    format(atom(Text),
           'блюдо "~w" стоит приготовить в первую очередь: оно израсходует скоропортящийся продукт "~w"',
           [RName, PName]).
fact_text_(menu_pair(First, Second), Text) :-
    recipe_name(First, FName),
    recipe_name(Second, SName),
    format(atom(Text), 'из доступных блюд складывается меню: "~w" и "~w"', [FName, SName]).
fact_text_(shopping_priority(Product, Count), Text) :-
    product_name(Product, Name),
    format(atom(Text),
           'продукт "~w" стоит купить в первую очередь: он открывает ~w блюд',
           [Name, Count]).
fact_text_(seasonal_pick(Recipe), Text) :-
    recipe_name(Recipe, Name),
    format(atom(Text), 'блюдо "~w" соответствует текущему сезону', [Name]).
fact_text_(needs_balance(Recipe, Taste), Text) :-
    recipe_name(Recipe, Name),
    taste_label(Taste, TasteName),
    format(atom(Text), 'в блюде "~w" преобладает ~w вкус, нужна корректировка', [Name, TasteName]).
fact_text_(worth_buying(Recipe, Product), Text) :-
    recipe_name(Recipe, RName),
    product_name(Product, PName),
    format(atom(Text), 'покупка "~w" откроет блюдо "~w"', [PName, RName]).
fact_text_(best_choice(Recipe), Text) :-
    recipe_name(Recipe, Name),
    format(atom(Text), 'лучший выбор на сегодня - блюдо "~w"', [Name]).
fact_text_(mode(substitution_search), Text) :-
    Text = 'доступных без замен блюд нет, система перешла в режим подбора замен'.
fact_text_(Fact, Text) :-
    format(atom(Text), '~p', [Fact]).
