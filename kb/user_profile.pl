% =====================================================================
% user_profile.pl
% Вариант 30. Система рецептов и кулинарных рекомендаций
%
% Назначение файла: рабочая память системы - динамическая часть базы
% знаний, описывающая текущего пользователя. В отличие от фактов
% о продуктах и рецептах, эти факты изменяются в ходе сеанса
% предикатами assert/1 и retract/1.
%
% Разделение базы знаний на статическую (продукты, рецепты, диеты)
% и динамическую (профиль пользователя) части позволяет выполнять
% вывод одними и теми же правилами для любого числа пользователей
% без изменения самих правил.
% =====================================================================
:- encoding(utf8).

% ---------------------------------------------------------------------
% ИНТЕРФЕЙС ФАЙЛА
% Предикаты, к которым обращаются остальные компоненты системы:
%   has_product/2
%   has_equipment/1
%   user_diet/1
%   user_allergen/1
%   user_skill/1
%   user_time_limit/1
%   user_portions/1
%   user_disliked/1
%   set_pantry/1
%   add_pantry_item/2
%   remove_pantry_item/1
%   set_equipment/1
%   set_diets/1
%   set_allergens/1
%   set_skill/1
%   set_time_limit/1
%   set_portions/1
%   set_disliked/1
%   reset_profile/0
%   default_profile/0
%   profile_summary/1
% Файл загружается в модуль user загрузчиком main.pl, поэтому все
% предикаты видны без квалификации именем модуля. Это важно для
% интеграции с Python: PySWIP выполняет запросы в контексте user.
% ---------------------------------------------------------------------

% ---------------------------------------------------------------------
% ОБЪЯВЛЕНИЕ ДИНАМИЧЕСКИХ ПРЕДИКАТОВ
% Директива dynamic обязательна: без нее обращение к предикату,
% для которого еще нет ни одного факта, завершается ошибкой
% existence_error, а не неудачей.
% ---------------------------------------------------------------------
:- dynamic has_product/2.      % has_product(Продукт, КоличествоГраммОрШтук)
:- dynamic has_equipment/1.    % has_equipment(ИдИнвентаря)
:- dynamic user_diet/1.        % user_diet(ИдДиеты)
:- dynamic user_allergen/1.    % user_allergen(ИдАллергена)
:- dynamic user_skill/1.       % user_skill(novice | amateur | advanced)
:- dynamic user_time_limit/1.  % user_time_limit(МаксМинут)
:- dynamic user_portions/1.    % user_portions(ТребуемоеЧислоПорций)
:- dynamic user_disliked/1.    % user_disliked(Продукт) - нелюбимый продукт

% ---------------------------------------------------------------------
% УСТАНОВКА СОДЕРЖИМОГО КЛАДОВОЙ
% set_pantry(+Список), где элемент списка - Продукт-Количество
% или просто Продукт (количество принимается достаточным).
% ---------------------------------------------------------------------
set_pantry(List) :-
    retractall(has_product(_, _)),
    forall(member(Item, List), assert_pantry_item(Item)).

assert_pantry_item(Product-Qty) :-
    !,
    assertz(has_product(Product, Qty)).
assert_pantry_item(Product) :-
    assertz(has_product(Product, unlimited)).

add_pantry_item(Product, Qty) :-
    retractall(has_product(Product, _)),
    assertz(has_product(Product, Qty)).

remove_pantry_item(Product) :-
    retractall(has_product(Product, _)).

% ---------------------------------------------------------------------
% УСТАНОВКА ОСТАЛЬНЫХ ЭЛЕМЕНТОВ ПРОФИЛЯ
% Каждый предикат сначала удаляет прежние факты, затем записывает
% новые - это защищает от накопления противоречивых сведений
% о пользователе при повторных вызовах из интерфейса.
% ---------------------------------------------------------------------
set_equipment(List) :-
    retractall(has_equipment(_)),
    forall(member(E, List), assertz(has_equipment(E))).

set_diets(List) :-
    retractall(user_diet(_)),
    forall(member(D, List), assertz(user_diet(D))).

set_allergens(List) :-
    retractall(user_allergen(_)),
    forall(member(A, List), assertz(user_allergen(A))).

set_skill(Skill) :-
    retractall(user_skill(_)),
    assertz(user_skill(Skill)).

set_time_limit(Minutes) :-
    retractall(user_time_limit(_)),
    assertz(user_time_limit(Minutes)).

set_portions(N) :-
    retractall(user_portions(_)),
    assertz(user_portions(N)).

set_disliked(List) :-
    retractall(user_disliked(_)),
    forall(member(P, List), assertz(user_disliked(P))).

% ---------------------------------------------------------------------
% ПОЛНЫЙ СБРОС ПРОФИЛЯ
% ---------------------------------------------------------------------
reset_profile :-
    retractall(has_product(_, _)),
    retractall(has_equipment(_)),
    retractall(user_diet(_)),
    retractall(user_allergen(_)),
    retractall(user_skill(_)),
    retractall(user_time_limit(_)),
    retractall(user_portions(_)),
    retractall(user_disliked(_)).

% ---------------------------------------------------------------------
% ПРОФИЛЬ ПО УМОЛЧАНИЮ
% Используется для демонстрационного и тестового запуска системы:
% типовая кладовая горожанина и стандартный набор кухонной техники.
% ---------------------------------------------------------------------
default_profile :-
    reset_profile,
    set_pantry([ potato-600, carrot-300, onion-200, garlic-50, tomato-500,
                 cucumber-300, bell_pepper-200, cabbage-400, beet-300,
                 egg-10, milk-500, butter-200, sour_cream-200, cheese-200,
                 chicken-700, beef-500,
                 pasta-500, rice-500, buckwheat-400, wheat_flour-1000,
                 sunflower_oil-1000, olive_oil-500,
                 salt-unlimited, pepper_black-unlimited, bay_leaf-unlimited,
                 paprika-unlimited, water-unlimited,
                 tomato_paste-200, sugar-1000, apple-500 ]),
    set_equipment([stove, oven, pan, pot, knife, bowl, grater, blender,
                   baking_tray, mixer]),
    set_diets([]),
    set_allergens([]),
    set_skill(amateur),
    set_time_limit(90),
    set_portions(4),
    set_disliked([]).

% ---------------------------------------------------------------------
% СВОДКА ПО ПРОФИЛЮ
% profile_summary(-Сводка) возвращает структуру
% profile(Продукты, Инвентарь, Диеты, Аллергены, Навык, ЛимитВремени, Порции)
% для передачи в интерфейсный слой одним запросом.
% ---------------------------------------------------------------------
profile_summary(profile(Products, Equipment, Diets, Allergens, Skill, TimeLimit, Portions)) :-
    findall(P-Q, has_product(P, Q), Products),
    findall(E, has_equipment(E), Equipment),
    findall(D, user_diet(D), Diets),
    findall(A, user_allergen(A), Allergens),
    ( user_skill(Skill)         -> true ; Skill = amateur ),
    ( user_time_limit(TimeLimit)-> true ; TimeLimit = 120 ),
    ( user_portions(Portions)   -> true ; Portions = 2 ).
