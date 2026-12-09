% =====================================================================
% frames.pl
% Вариант 30. Система рецептов и кулинарных рекомендаций
%
% Назначение файла: фреймовая модель представления знаний. Логические
% правила из rules_core.pl отвечают на вопрос "что следует из фактов";
% фреймы отвечают на другой вопрос - "что известно об объекте" - и
% дают это знание в виде структуры слотов с наследованием.
%
% Реализованы все четыре механизма, характерные для фреймовой модели:
%   1) иерархия фреймов с отношением "класс - подкласс";
%   2) наследование значений слотов от предков;
%   3) значения слотов по умолчанию, перекрываемые на нижнем уровне;
%   4) присоединенные процедуры (демоны) типа if-needed, вычисляющие
%      значение слота в момент обращения, а не хранящие его.
%
% Третий и четвертый механизмы и составляют практический смысл
% фреймовой модели в этой системе: калорийность, класс времени и
% вкусовой профиль блюда НЕ хранятся, а выводятся из базы знаний
% при обращении к соответствующему слоту, поэтому рассогласование
% между фактами и фреймами невозможно в принципе.
% =====================================================================
:- encoding(utf8).

% =====================================================================
% 1. ИЕРАРХИЯ ФРЕЙМОВ
% frame(Фрейм, РодительскийФрейм)
% =====================================================================
frame(food_object,      root_frame).

% --- Ветвь блюд ---
frame(dish,             food_object).
frame(soup_dish,        dish).
frame(salad_dish,       dish).
frame(main_dish,        dish).
frame(side_dish,        dish).
frame(breakfast_dish,   dish).
frame(baking_dish,      dish).
frame(drink_dish,       dish).

% --- Ветвь продуктов ---
frame(product_object,   food_object).
frame(perishable_object,product_object).
frame(storable_object,  product_object).

% frame_ancestor(?Фрейм, ?Предок)
% Перебор предков в порядке возрастания удаленности: сначала сам
% фрейм, затем родитель, затем прародитель. Порядок перебора важен -
% именно он задает правило "ближайшее определение слота побеждает".
frame_ancestor(Frame, Frame) :-
    frame(Frame, _).
frame_ancestor(Frame, Ancestor) :-
    frame(Frame, Parent),
    frame_ancestor(Parent, Ancestor).

% =====================================================================
% 2. СЛОТЫ ФРЕЙМОВ
% slot(Фрейм, Слот, Значение)         - собственное значение слота
% slot_default(Фрейм, Слот, Значение) - значение по умолчанию
% slot_demon(Фрейм, Слот, Процедура)  - присоединенная процедура
% =====================================================================

% --- Собственные значения ---
slot(food_object,     domain,         'кулинария').
slot(dish,            kind,           'блюдо').
slot(soup_dish,       serve_temp,     hot).
slot(soup_dish,       liquid,         yes).
slot(soup_dish,       tableware,      'глубокая тарелка').
slot(salad_dish,      serve_temp,     cold).
slot(salad_dish,      liquid,         no).
slot(salad_dish,      tableware,      'салатник').
slot(main_dish,       serve_temp,     hot).
slot(main_dish,       tableware,      'плоская тарелка').
slot(side_dish,       serve_temp,     hot).
slot(side_dish,       role_in_meal,   'гарнир').
slot(breakfast_dish,  serve_temp,     hot).
slot(breakfast_dish,  time_of_day,    'утро').
slot(baking_dish,     serve_temp,     warm).
slot(baking_dish,     oven_required,  yes).
slot(baking_dish,     tableware,      'десертная тарелка').
slot(drink_dish,      serve_temp,     cold).
slot(drink_dish,      liquid,         yes).
slot(drink_dish,      tableware,      'стакан').

slot(product_object,  kind,           'продукт').
slot(perishable_object, storage,      'холодильник').
slot(perishable_object, use_first,    yes).
slot(storable_object,   storage,      'кладовая').

% --- Значения по умолчанию ---
% Наследуются всеми потомками, если те не переопределили слот.
slot_default(food_object, edible,       yes).
slot_default(dish,        role_in_meal, 'основное').
slot_default(dish,        serve_temp,   hot).
slot_default(dish,        liquid,       no).
slot_default(dish,        tableware,    'плоская тарелка').
slot_default(dish,        oven_required,no).
slot_default(dish,        time_of_day,  'любое').
slot_default(product_object, storage,   'кладовая').
slot_default(product_object, use_first, no).

% --- Присоединенные процедуры (демоны типа if-needed) ---
% slot_demon(Фрейм, Слот, Процедура): значение слота вычисляется
% вызовом call(Процедура, Экземпляр, Значение). Демон объявляется
% на уровне фрейма dish и наследуется всеми видами блюд.
slot_demon(dish, name,           recipe_name).
slot_demon(dish, cuisine,        demon_cuisine).
slot_demon(dish, cooking_time,   demon_cooking_time).
slot_demon(dish, time_class,     time_class).
slot_demon(dish, difficulty,     demon_difficulty).
slot_demon(dish, portions,       demon_portions).
slot_demon(dish, kcal,           recipe_kcal_per_portion).
slot_demon(dish, ingredients,    demon_ingredients).
slot_demon(dish, key_ingredients,demon_key_ingredients).
slot_demon(dish, steps,          demon_steps).
slot_demon(dish, equipment,      recipe_equipment).
slot_demon(dish, flavor_profile, flavor_profile).
slot_demon(dish, seasonality,    seasonal_score).

slot_demon(product_object, name,       product_name).
slot_demon(product_object, category,   demon_product_category).
slot_demon(product_object, shelf_life, demon_shelf_life).
slot_demon(product_object, kcal,       demon_product_kcal).

% --- Реализация демонов ---
% Каждый демон извлекает значение из фактов базы знаний. Таким
% образом фреймовая и логическая модели работают с одними и теми же
% фактами, а не дублируют их.
demon_cuisine(Recipe, Cuisine) :-
    recipe(Recipe, _, Cuisine, _, _, _, _).

demon_cooking_time(Recipe, Time) :-
    recipe(Recipe, _, _, Time, _, _, _).

demon_difficulty(Recipe, Difficulty) :-
    recipe(Recipe, _, _, _, Difficulty, _, _).

demon_portions(Recipe, Portions) :-
    recipe(Recipe, _, _, _, _, Portions, _).

demon_ingredients(Recipe, List) :-
    findall(Product-Qty-Unit,
            ingredient(Recipe, Product, Qty, Unit, _),
            List).

demon_key_ingredients(Recipe, List) :-
    setof_or_empty(Product, Q^U^ingredient(Recipe, Product, Q, U, key), List).

demon_steps(Recipe, List) :-
    findall(N-Text,
            step(Recipe, N, Text, _),
            Unsorted),
    keysort(Unsorted, List).

demon_product_category(Product, Category) :-
    product(Product, _, Category, _, _, _).

demon_shelf_life(Product, Days) :-
    product(Product, _, _, Days, _, _).

demon_product_kcal(Product, Kcal) :-
    product(Product, _, _, _, Kcal, _).

% =====================================================================
% 3. ПРИВЯЗКА ЭКЗЕМПЛЯРОВ К ФРЕЙМАМ
% =====================================================================

% instance_of(?Экземпляр, ?Фрейм)
% Рецепты и продукты из базы знаний автоматически становятся
% экземплярами соответствующих фреймов. Отдельных фактов привязки
% в базе знаний нет: класс блюда уже записан в факте recipe/7,
% а скоропортящесть выводится из срока хранения.
instance_of(Recipe, Frame) :-
    recipe(Recipe, _, _, _, _, _, Class),
    dish_class_frame(Class, Frame).
instance_of(Product, perishable_object) :-
    product(Product, _, _, _, _, _),
    perishable(Product).
instance_of(Product, storable_object) :-
    product(Product, _, _, _, _, _),
    \+ perishable(Product).

dish_class_frame(soup,      soup_dish).
dish_class_frame(salad,     salad_dish).
dish_class_frame(main,      main_dish).
dish_class_frame(side,      side_dish).
dish_class_frame(breakfast, breakfast_dish).
dish_class_frame(baking,    baking_dish).
dish_class_frame(drink,     drink_dish).

% instance_slot_override(Экземпляр, Слот, Значение)
% Переопределение слота на уровне конкретного экземпляра: самый
% высокий приоритет, перекрывает и наследование, и демонов.
% Пример - винегрет подается холодным, хотя в его приготовлении
% есть варка, а шарлотка остается теплой дольше обычной выпечки.
:- dynamic instance_slot_override/3.

instance_slot_override(vinaigrette,     serve_temp,   cold).
instance_slot_override(olivier,         serve_temp,   cold).
instance_slot_override(hummus,          serve_temp,   cold).
instance_slot_override(hummus,          role_in_meal, 'закуска').
instance_slot_override(apple_charlotte, role_in_meal, 'десерт').
instance_slot_override(green_smoothie,  time_of_day,  'утро').
instance_slot_override(risotto_mushroom,tableware,    'глубокая тарелка').

% =====================================================================
% 4. ПОЛУЧЕНИЕ ЗНАЧЕНИЯ СЛОТА
% =====================================================================

% slot_value(+Экземпляр, +Слот, -Значение)
% Порядок разрешения значения слота (первое найденное побеждает):
%   1) переопределение на уровне экземпляра;
%   2) собственное значение слота у ближайшего фрейма-предка;
%   3) значение по умолчанию у ближайшего фрейма-предка;
%   4) вычисление присоединенной процедурой.
%
% Демон стоит последним сознательно: если значение слота явно
% задано в иерархии, вычислять его не нужно. Обратный порядок
% привел бы к тому, что переопределения на уровне экземпляра
% никогда не срабатывали бы для вычислимых слотов.
slot_value(Instance, Slot, Value) :-
    slot_value_with_origin(Instance, Slot, Value, _).

% slot_value_with_origin(+Экземпляр, +Слот, -Значение, -Источник)
% Та же логика, но дополнительно возвращает источник значения.
% Источник используется модулем объяснений: пользователю важно
% понимать, что подача холодной - это свойство класса салатов,
% а калорийность вычислена по ингредиентному составу.
slot_value_with_origin(Instance, Slot, Value, override) :-
    instance_slot_override(Instance, Slot, Value),
    !.
slot_value_with_origin(Instance, Slot, Value, inherited(Owner)) :-
    instance_of(Instance, Frame),
    frame_ancestor(Frame, Owner),
    slot(Owner, Slot, Value),
    !.
slot_value_with_origin(Instance, Slot, Value, default(Owner)) :-
    instance_of(Instance, Frame),
    frame_ancestor(Frame, Owner),
    slot_default(Owner, Slot, Value),
    !.
slot_value_with_origin(Instance, Slot, Value, computed(Owner, Demon)) :-
    instance_of(Instance, Frame),
    frame_ancestor(Frame, Owner),
    slot_demon(Owner, Slot, Demon),
    !,
    call(Demon, Instance, Value).

% frame_slots(+Фрейм, -Список)
% Все слоты, определенные для фрейма с учетом наследования.
frame_slots(Frame, Slots) :-
    setof_or_empty(Slot,
                   Owner^Value^Demon^( frame_ancestor(Frame, Owner),
                                       ( slot(Owner, Slot, Value)
                                       ; slot_default(Owner, Slot, Value)
                                       ; slot_demon(Owner, Slot, Demon)
                                       ) ),
                   Slots).

% describe_instance(+Экземпляр, -Описание)
% Полное фреймовое описание объекта: список элементов
% slot(Слот, Значение, Источник). Это основная точка входа
% во фреймовую модель для интерфейсного слоя.
describe_instance(Instance, Description) :-
    instance_of(Instance, Frame),
    frame_slots(Frame, Slots),
    findall(slot(Slot, Value, Origin),
            ( member(Slot, Slots),
              slot_value_with_origin(Instance, Slot, Value, Origin) ),
            Description).

% frame_tree(-Дерево)
% Иерархия фреймов в виде списка пар Фрейм-Родитель для построения
% графического представления фреймовой сети.
frame_tree(Tree) :-
    findall(Frame-Parent, frame(Frame, Parent), Tree).
