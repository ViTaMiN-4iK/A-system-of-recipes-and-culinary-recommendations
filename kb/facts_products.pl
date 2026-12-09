% =====================================================================
% facts_products.pl
% Курсовая работа по дисциплине "Языки инженерии знаний"
% Вариант 30. Система рецептов и кулинарных рекомендаций
%
% Назначение файла: декларативное описание продуктовой части предметной
% области - иерархия категорий, продукты, вкусовые профили, сезонность,
% таблица замен и таблица пищевой совместимости.
% =====================================================================
:- encoding(utf8).

% ---------------------------------------------------------------------
% ИНТЕРФЕЙС ФАЙЛА
% Предикаты, к которым обращаются остальные компоненты системы:
%   category/3
%   product/6
%   flavor/3
%   substitute/5
%   incompatible/3
%   month_season/2
%   season_name/2
% Файл загружается в модуль user загрузчиком main.pl, поэтому все
% предикаты видны без квалификации именем модуля. Это важно для
% интеграции с Python: PySWIP выполняет запросы в контексте user.
% ---------------------------------------------------------------------

% ---------------------------------------------------------------------
% ИЕРАРХИЯ КАТЕГОРИЙ
% category(ИдКатегории, Наименование, ИдРодительскойКатегории)
% Корень иерархии - food, у него родитель root (служебная вершина).
% Иерархия обходится рекурсивным правилом is_subcategory/2 (rules_core.pl).
% ---------------------------------------------------------------------
category(food,             'Продукты питания',         root).

category(vegetable,        'Овощи',                    food).
category(root_vegetable,   'Корнеплоды',               vegetable).
category(leafy,            'Листовые овощи',           vegetable).
category(nightshade,       'Пасленовые',               vegetable).
category(allium,           'Луковые',                  vegetable).
category(squash,           'Тыквенные',                vegetable).

category(fruit,            'Фрукты',                   food).
category(berry,            'Ягоды',                    food).
category(mushroom,         'Грибы',                    food).

category(animal_protein,   'Животный белок',           food).
category(meat,             'Мясо',                     animal_protein).
category(poultry,          'Птица',                    meat).
category(red_meat,         'Красное мясо',             meat).
category(fish,             'Рыба',                     animal_protein).
category(seafood,          'Морепродукты',             animal_protein).
category(egg_cat,          'Яйца',                     animal_protein).

category(dairy,            'Молочные продукты',        food).
category(hard_dairy,       'Сыры',                     dairy).
category(fermented_dairy,  'Кисломолочные продукты',   dairy).

category(grain,            'Зерновые и крупы',         food).
category(gluten_grain,     'Глютеносодержащие злаки',  grain).
category(gluten_free_grain,'Безглютеновые крупы',      grain).

category(legume,           'Бобовые',                  food).
category(nut,              'Орехи и семена',           food).
category(oil,              'Растительные масла',       food).
category(spice,            'Специи и пряности',        food).
category(herb,             'Свежая зелень',            spice).
category(sweetener,        'Сладкое',                  food).
category(sauce,            'Соусы и концентраты',      food).
category(other,            'Прочее',                   food).

% ---------------------------------------------------------------------
% ПРОДУКТЫ
% product(Ид, Наименование, Категория, СрокХраненияДней, КкалНа100г, Сезоны)
%
% СрокХраненияДней - ориентировочный срок хранения в бытовом холодильнике,
% используется правилом perishable/1 и подсказками по планированию закупок.
% Сезоны - список из [spring, summer, autumn, winter]; атом all_year
% означает круглогодичную доступность продукта.
% ---------------------------------------------------------------------

% --- Овощи: корнеплоды ---
product(potato,        'Картофель',            root_vegetable,     90, 77,  [autumn, winter]).
product(carrot,        'Морковь',              root_vegetable,     60, 35,  [autumn, winter]).
product(beet,          'Свекла',               root_vegetable,     90, 43,  [autumn, winter]).
product(radish,        'Редис',                root_vegetable,     10, 16,  [spring, summer]).

% --- Овощи: листовые ---
product(cabbage,       'Капуста белокочанная', leafy,              45, 28,  [autumn, winter]).
product(spinach,       'Шпинат',               leafy,               5, 23,  [spring, summer]).
product(lettuce,       'Салат листовой',       leafy,               5, 15,  [spring, summer]).

% --- Овощи: пасленовые ---
product(tomato,        'Помидоры',             nightshade,         10, 20,  [summer, autumn]).
product(bell_pepper,   'Перец болгарский',     nightshade,         14, 27,  [summer, autumn]).
product(eggplant,      'Баклажан',             nightshade,         10, 24,  [summer, autumn]).

% --- Овощи: луковые ---
product(onion,         'Лук репчатый',         allium,            120, 41,  all_year).
product(garlic,        'Чеснок',               allium,            150, 143, all_year).

% --- Овощи: тыквенные ---
product(zucchini,      'Кабачок',              squash,             14, 24,  [summer, autumn]).
product(pumpkin,       'Тыква',                squash,             90, 28,  [autumn, winter]).
product(cucumber,      'Огурцы',               squash,             10, 15,  [spring, summer]).

% --- Фрукты и ягоды ---
product(apple,         'Яблоки',               fruit,              60, 52,  [autumn, winter]).
product(lemon,         'Лимон',                fruit,              30, 29,  all_year).
product(banana,        'Банан',                fruit,               7, 96,  all_year).
product(strawberry,    'Земляника садовая',    berry,               3, 41,  [summer]).

% --- Грибы ---
product(champignon,    'Шампиньоны',           mushroom,            7, 22,  all_year).
product(porcini,       'Белые грибы',          mushroom,            3, 34,  [summer, autumn]).

% --- Мясо и птица ---
product(beef,          'Говядина',             red_meat,            4, 187, all_year).
product(pork,          'Свинина',              red_meat,            4, 259, all_year).
product(chicken,       'Курица',               poultry,             3, 190, all_year).
product(turkey,        'Индейка',              poultry,             3, 157, all_year).
product(bacon,         'Бекон',                red_meat,           14, 417, all_year).

% --- Рыба и морепродукты ---
product(salmon,        'Лосось',               fish,                2, 208, all_year).
product(cod,           'Треска',               fish,                2, 82,  all_year).
product(shrimp,        'Креветки',             seafood,             2, 99,  all_year).

% --- Яйца ---
product(egg,           'Яйцо куриное',         egg_cat,            25, 157, all_year).

% --- Молочные продукты ---
product(milk,          'Молоко',               dairy,               7, 64,  all_year).
product(cream,         'Сливки 20 процентов',  dairy,               7, 206, all_year).
product(butter,        'Масло сливочное',      dairy,              30, 748, all_year).
product(sour_cream,    'Сметана',              fermented_dairy,    10, 206, all_year).
product(yogurt,        'Йогурт натуральный',   fermented_dairy,    10, 66,  all_year).
product(cheese,        'Сыр твердый',          hard_dairy,         30, 364, all_year).
product(feta,          'Сыр фета',             hard_dairy,         14, 264, all_year).
product(parmesan,      'Пармезан',             hard_dairy,         60, 392, all_year).

% --- Зерновые и крупы ---
product(wheat_flour,   'Мука пшеничная',       gluten_grain,      365, 334, all_year).
product(pasta,         'Макароны',             gluten_grain,      365, 337, all_year).
product(bread,         'Хлеб',                 gluten_grain,        4, 242, all_year).
product(oats,          'Овсяные хлопья',       gluten_grain,      180, 352, all_year).
product(rice,          'Рис',                  gluten_free_grain, 365, 344, all_year).
product(buckwheat,     'Крупа гречневая',      gluten_free_grain, 365, 308, all_year).
product(rice_flour,    'Мука рисовая',         gluten_free_grain, 240, 366, all_year).

% --- Бобовые ---
product(lentils,       'Чечевица красная',     legume,            365, 314, all_year).
product(chickpeas,     'Нут',                  legume,            365, 364, all_year).
product(beans,         'Фасоль',               legume,            365, 298, all_year).

% --- Орехи, семена, масла ---
product(walnut,        'Грецкий орех',         nut,               120, 654, [autumn]).
product(almond,        'Миндаль',              nut,               180, 579, all_year).
product(sesame,        'Кунжут',               nut,               180, 573, all_year).
product(olive_oil,     'Масло оливковое',      oil,               365, 884, all_year).
product(sunflower_oil, 'Масло подсолнечное',   oil,               365, 899, all_year).
product(coconut_milk,  'Молоко кокосовое',     oil,                14, 230, all_year).

% --- Специи и зелень ---
product(salt,          'Соль',                 spice,            3650, 0,   all_year).
product(pepper_black,  'Перец черный',         spice,             720, 251, all_year).
product(paprika,       'Паприка',              spice,             540, 282, all_year).
product(bay_leaf,      'Лавровый лист',        spice,             720, 313, all_year).
product(cumin,         'Зира',                 spice,             540, 375, all_year).
product(dill,          'Укроп',                herb,                5, 38,  [spring, summer]).
product(parsley,       'Петрушка',             herb,                5, 49,  [spring, summer, autumn]).
product(basil,         'Базилик',              herb,                4, 23,  [summer]).

% --- Сладкое ---
product(sugar,         'Сахар',                sweetener,        1095, 399, all_year).
product(honey,         'Мед натуральный',      sweetener,        1095, 329, all_year).

% --- Соусы и концентраты ---
product(tomato_paste,  'Томатная паста',       sauce,              60, 82,  all_year).
product(soy_sauce,     'Соевый соус',          sauce,             365, 53,  all_year).
product(vinegar,       'Уксус столовый',       sauce,            1095, 11,  all_year).
product(broth,         'Бульон',               sauce,               3, 15,  all_year).
product(water,         'Вода',                 other,            3650, 0,   all_year).

% ---------------------------------------------------------------------
% ВКУСОВЫЕ ПРОФИЛИ ПРОДУКТОВ
% flavor(Продукт, Вкус, Интенсивность)
% Вкус: sweet (сладкий), sour (кислый), salty (соленый), bitter (горький),
%       umami (умами), spicy (острый).
% Интенсивность: целое число от 1 до 5.
% Используется правилом flavor_balance/3 для оценки баланса вкусов блюда.
% ---------------------------------------------------------------------
flavor(tomato,        sour,   3).
flavor(tomato,        umami,  3).
flavor(tomato_paste,  umami,  4).
flavor(tomato_paste,  sour,   3).
flavor(lemon,         sour,   5).
flavor(vinegar,       sour,   5).
flavor(yogurt,        sour,   2).
flavor(sour_cream,    sour,   2).
flavor(sugar,         sweet,  5).
flavor(honey,         sweet,  5).
flavor(apple,         sweet,  3).
flavor(apple,         sour,   2).
flavor(banana,        sweet,  4).
flavor(strawberry,    sweet,  3).
flavor(carrot,        sweet,  2).
flavor(beet,          sweet,  3).
flavor(pumpkin,       sweet,  3).
flavor(onion,         sweet,  2).
flavor(salt,          salty,  5).
flavor(soy_sauce,     salty,  4).
flavor(soy_sauce,     umami,  4).
flavor(cheese,        salty,  3).
flavor(cheese,        umami,  3).
flavor(parmesan,      umami,  5).
flavor(parmesan,      salty,  4).
flavor(feta,          salty,  4).
flavor(bacon,         salty,  4).
flavor(bacon,         umami,  4).
flavor(champignon,    umami,  3).
flavor(porcini,       umami,  5).
flavor(beef,          umami,  4).
flavor(pork,          umami,  3).
flavor(chicken,       umami,  2).
flavor(turkey,        umami,  2).
flavor(salmon,        umami,  3).
flavor(cod,           umami,  2).
flavor(shrimp,        umami,  3).
flavor(egg,           umami,  2).
flavor(pepper_black,  spicy,  3).
flavor(paprika,       spicy,  2).
flavor(garlic,        spicy,  3).
flavor(radish,        spicy,  2).
flavor(cumin,         bitter, 2).
flavor(bay_leaf,      bitter, 2).
flavor(eggplant,      bitter, 2).
flavor(spinach,       bitter, 2).
flavor(walnut,        bitter, 2).
flavor(basil,         bitter, 1).
flavor(parsley,       bitter, 1).
flavor(lettuce,       bitter, 1).
flavor(olive_oil,     bitter, 1).

% ---------------------------------------------------------------------
% ТАБЛИЦА ЗАМЕН ПРОДУКТОВ
% substitute(Исходный, Заменитель, Коэффициент, Контекст, Качество)
%
% Коэффициент - множитель количества: Заменителя = Исходного * Коэффициент.
% Контекст: any | baking | frying | soup | salad | sauce - в каком классе
%           блюд замена допустима.
% Качество: full (равноценная), good (незначительная потеря),
%           acceptable (заметная потеря), emergency (только вынужденно).
%
% Источник знаний: кулинарные справочники и диетологические таблицы
% взаимозаменяемости продуктов.
% ---------------------------------------------------------------------
substitute(sour_cream,    yogurt,        1.0,  any,    good).
substitute(sour_cream,    cream,         1.0,  sauce,  good).
substitute(sour_cream,    coconut_milk,  1.0,  soup,   acceptable).
substitute(yogurt,        sour_cream,    1.0,  any,    good).
substitute(cream,         coconut_milk,  1.0,  sauce,  acceptable).
substitute(cream,         milk,          1.0,  soup,   acceptable).
substitute(milk,          water,         1.0,  any,    emergency).
substitute(milk,          coconut_milk,  1.0,  any,    good).
substitute(butter,        olive_oil,     0.8,  frying, good).
substitute(butter,        sunflower_oil, 0.8,  frying, acceptable).
substitute(olive_oil,     sunflower_oil, 1.0,  frying, good).
substitute(sunflower_oil, olive_oil,     1.0,  any,    full).
substitute(beef,          pork,          1.0,  any,    good).
substitute(pork,          beef,          1.0,  any,    good).
substitute(chicken,       turkey,        1.0,  any,    full).
substitute(turkey,        chicken,       1.0,  any,    full).
substitute(cod,           salmon,        1.0,  any,    good).
substitute(salmon,        cod,           1.0,  any,    acceptable).
substitute(wheat_flour,   rice_flour,    0.9,  baking, acceptable).
substitute(wheat_flour,   oats,          1.0,  baking, acceptable).
substitute(pasta,         rice,          1.0,  any,    acceptable).
substitute(sugar,         honey,         0.8,  any,    good).
substitute(honey,         sugar,         1.25, any,    good).
substitute(lemon,         vinegar,       0.5,  any,    acceptable).
substitute(vinegar,       lemon,         2.0,  salad,  good).
substitute(cheese,        feta,          1.0,  salad,  good).
substitute(parmesan,      cheese,        1.0,  any,    acceptable).
substitute(feta,          cheese,        1.0,  salad,  acceptable).
substitute(egg,           banana,        0.5,  baking, acceptable).
substitute(champignon,    porcini,       1.0,  any,    full).
substitute(porcini,       champignon,    1.0,  any,    acceptable).
substitute(broth,         water,         1.0,  soup,   acceptable).
substitute(zucchini,      eggplant,      1.0,  frying, good).
substitute(basil,         parsley,       1.0,  any,    acceptable).
substitute(dill,          parsley,       1.0,  any,    good).
substitute(lentils,       chickpeas,     1.0,  soup,   acceptable).
substitute(bell_pepper,   tomato,        1.0,  any,    acceptable).

% ---------------------------------------------------------------------
% ПИЩЕВАЯ СОВМЕСТИМОСТЬ
% incompatible(ПродуктA, ПродуктB, Причина)
% Отношение симметричное; симметрия обеспечивается правилом
% products_conflict/3 в rules_advanced.pl, поэтому каждая пара
% записывается в базе знаний один раз.
%
% Источник знаний: таблицы совместимости продуктов и рекомендации
% по сочетаемости вкусов.
% ---------------------------------------------------------------------
incompatible(milk,       cod,        'молоко и рыба плохо сочетаются по вкусу и тяжелы для совместного переваривания').
incompatible(milk,       salmon,     'молоко и рыба плохо сочетаются по вкусу и тяжелы для совместного переваривания').
incompatible(milk,       cucumber,   'молоко в сочетании со свежими огурцами вызывает брожение').
incompatible(cheese,     salmon,     'сыр перебивает вкус красной рыбы').
incompatible(parmesan,   shrimp,     'в итальянской традиции сыр не подают к морепродуктам').
incompatible(milk,       tomato,     'кислота томатов створаживает молоко').
incompatible(honey,      broth,      'мед при нагревании свыше 60 градусов теряет полезные свойства').
incompatible(strawberry, garlic,     'конфликт сладкого и остро-пряного вкуса').
incompatible(banana,     beef,       'сочетание сладкого фрукта и красного мяса не образует вкусового баланса').
incompatible(vinegar,    milk,       'уксус створаживает молоко').

% ---------------------------------------------------------------------
% КАЛЕНДАРЬ СЕЗОНОВ
% month_season(НомерМесяца, Сезон) - используется правилом current_season/1
% для автоматического определения текущего сезона по системным часам.
% ---------------------------------------------------------------------
month_season(1,  winter).
month_season(2,  winter).
month_season(3,  spring).
month_season(4,  spring).
month_season(5,  spring).
month_season(6,  summer).
month_season(7,  summer).
month_season(8,  summer).
month_season(9,  autumn).
month_season(10, autumn).
month_season(11, autumn).
month_season(12, winter).

season_name(spring, 'весна').
season_name(summer, 'лето').
season_name(autumn, 'осень').
season_name(winter, 'зима').
