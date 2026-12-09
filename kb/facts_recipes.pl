% =====================================================================
% facts_recipes.pl
% Вариант 30. Система рецептов и кулинарных рекомендаций
%
% Назначение файла: рецептурная часть базы знаний - перечень рецептов,
% их ингредиентный состав, технологические шаги и требуемый кухонный
% инвентарь.
% =====================================================================
:- encoding(utf8).

% ---------------------------------------------------------------------
% ИНТЕРФЕЙС ФАЙЛА
% Предикаты, к которым обращаются остальные компоненты системы:
%   recipe/7
%   ingredient/5
%   step/4
%   equipment/3
% Файл загружается в модуль user загрузчиком main.pl, поэтому все
% предикаты видны без квалификации именем модуля. Это важно для
% интеграции с Python: PySWIP выполняет запросы в контексте user.
% ---------------------------------------------------------------------

% ---------------------------------------------------------------------
% КУХОННЫЙ ИНВЕНТАРЬ
% equipment(Ид, Наименование, Класс)
% Класс: heat (тепловая обработка), mech (механическая обработка),
%        util (вспомогательный инвентарь).
% ---------------------------------------------------------------------
equipment(stove,       'Плита',      heat).
equipment(oven,        'Духовка',    heat).
equipment(pan,         'Сковорода',  heat).
equipment(pot,         'Кастрюля',   heat).
equipment(baking_tray, 'Противень',  heat).
equipment(steamer,     'Пароварка',  heat).
equipment(blender,     'Блендер',    mech).
equipment(mixer,       'Миксер',     mech).
equipment(grater,      'Терка',      mech).
equipment(knife,       'Нож',        util).
equipment(bowl,        'Салатник',   util).

% ---------------------------------------------------------------------
% РЕЦЕПТЫ
% recipe(Ид, Наименование, Кухня, ВремяМин, Сложность, Порции, КлассБлюда)
%
% Сложность: easy | medium | advanced - сопоставляется с уровнем навыка
%            пользователя правилом skill_sufficient/2.
% КлассБлюда: soup | salad | main | side | breakfast | baking | drink -
%            определяет контекст допустимости замены продуктов
%            (см. dish_context/2 в rules_advanced.pl).
% ---------------------------------------------------------------------
recipe(borsch,            'Борщ',                                russian,    120, medium,   6, soup).
recipe(olivier,           'Салат Оливье',                        russian,     60, easy,     6, salad).
recipe(buckwheat_mushroom,'Гречневая каша с грибами',            russian,     30, easy,     2, side).
recipe(omelette,          'Омлет с сыром',                       french,      10, easy,     1, breakfast).
recipe(shakshuka,         'Шакшука',                             middle_east,  25, easy,     2, breakfast).
recipe(pasta_carbonara,   'Паста карбонара',                     italian,     25, medium,   2, main).
recipe(pasta_pomodoro,    'Паста с томатным соусом',             italian,     20, easy,     2, main).
recipe(risotto_mushroom,  'Ризотто с белыми грибами',            italian,     45, advanced, 2, main).
recipe(greek_salad,       'Греческий салат',                     greek,       15, easy,     2, salad).
recipe(hummus,            'Хумус',                               middle_east,  20, easy,     4, salad).
recipe(lentil_soup,       'Суп-пюре из красной чечевицы',        middle_east,  35, easy,     4, soup).
recipe(baked_salmon,      'Лосось, запеченный с лимоном',        european,    30, easy,     2, main).
recipe(chicken_cutlets,   'Котлеты из курицы',                   russian,     40, medium,   4, main).
recipe(beef_stew,         'Говядина, тушеная с овощами',         european,   120, medium,   4, main).
recipe(ratatouille,       'Рататуй',                             french,      60, medium,   4, main).
recipe(pumpkin_soup,      'Крем-суп из тыквы',                   european,    40, easy,     4, soup).
recipe(oat_pancake,       'Овсяноблин',                          modern,      10, easy,     1, breakfast).
recipe(green_smoothie,    'Зеленый смузи',                       modern,       5, easy,     1, drink).
recipe(vinaigrette,       'Винегрет',                            russian,     50, easy,     4, salad).
recipe(fried_rice_veg,    'Рис с овощами по-азиатски',           asian,       30, easy,     2, main).
recipe(apple_charlotte,   'Шарлотка с яблоками',                 russian,     60, easy,     6, baking).
recipe(turkey_cutlets,    'Котлеты из индейки с кабачком',       modern,      35, medium,   4, main).
recipe(tomato_basil_salad,'Салат из помидоров с базиликом',      italian,     10, easy,     2, salad).
recipe(cod_steamed,       'Треска на пару с овощами',            european,    35, easy,     2, main).
recipe(spinach_cheese_salad,'Салат со шпинатом, сыром и орехом', modern,      15, easy,     2, salad).

% ---------------------------------------------------------------------
% ИНГРЕДИЕНТНЫЙ СОСТАВ
% ingredient(Рецепт, Продукт, Количество, Единица, Роль)
%
% Роль: key      - ключевой ингредиент, без него блюдо не готовится;
%       optional - необязательный, влияет только на качество;
%       spice    - специя или приправа, масштабируется нелинейно.
% Единица: g (граммы), ml (миллилитры), pc (штуки), tsp (чайная ложка),
%          tbsp (столовая ложка).
% Количество указано на число порций из факта recipe/7.
% ---------------------------------------------------------------------

% --- Борщ (6 порций) ---
ingredient(borsch, beef,          500,  g,    key).
ingredient(borsch, beet,          300,  g,    key).
ingredient(borsch, cabbage,       300,  g,    key).
ingredient(borsch, potato,        400,  g,    key).
ingredient(borsch, carrot,        150,  g,    key).
ingredient(borsch, onion,         100,  g,    key).
ingredient(borsch, tomato_paste,  60,   g,    key).
ingredient(borsch, water,         3000, ml,   key).
ingredient(borsch, salt,          2,    tsp,  spice).
ingredient(borsch, pepper_black,  1,    tsp,  spice).
ingredient(borsch, bay_leaf,      2,    pc,   spice).
ingredient(borsch, sour_cream,    120,  g,    optional).
ingredient(borsch, parsley,       20,   g,    optional).

% --- Салат Оливье (6 порций) ---
ingredient(olivier, potato,       400,  g,    key).
ingredient(olivier, carrot,       200,  g,    key).
ingredient(olivier, egg,          4,    pc,   key).
ingredient(olivier, cucumber,     200,  g,    key).
ingredient(olivier, onion,        60,   g,    optional).
ingredient(olivier, sour_cream,   200,  g,    key).
ingredient(olivier, salt,         1,    tsp,  spice).
ingredient(olivier, pepper_black, 1,    tsp,  spice).
ingredient(olivier, dill,         20,   g,    optional).

% --- Гречневая каша с грибами (2 порции) ---
ingredient(buckwheat_mushroom, buckwheat,     200, g,   key).
ingredient(buckwheat_mushroom, champignon,    200, g,   key).
ingredient(buckwheat_mushroom, onion,         80,  g,   key).
ingredient(buckwheat_mushroom, sunflower_oil, 30,  ml,  key).
ingredient(buckwheat_mushroom, water,         400, ml,  key).
ingredient(buckwheat_mushroom, salt,          1,   tsp, spice).
ingredient(buckwheat_mushroom, pepper_black,  1,   tsp, spice).

% --- Омлет с сыром (1 порция) ---
ingredient(omelette, egg,          3,  pc,  key).
ingredient(omelette, milk,         50, ml,  key).
ingredient(omelette, cheese,       50, g,   key).
ingredient(omelette, butter,       15, g,   key).
ingredient(omelette, salt,         1,  tsp, spice).

% --- Шакшука (2 порции) ---
ingredient(shakshuka, egg,          4,   pc,  key).
ingredient(shakshuka, tomato,       400, g,   key).
ingredient(shakshuka, bell_pepper,  150, g,   key).
ingredient(shakshuka, onion,        100, g,   key).
ingredient(shakshuka, garlic,       10,  g,   key).
ingredient(shakshuka, olive_oil,    30,  ml,  key).
ingredient(shakshuka, paprika,      1,   tsp, spice).
ingredient(shakshuka, cumin,        1,   tsp, spice).
ingredient(shakshuka, salt,         1,   tsp, spice).
ingredient(shakshuka, parsley,      15,  g,   optional).

% --- Паста карбонара (2 порции) ---
ingredient(pasta_carbonara, pasta,        200, g,   key).
ingredient(pasta_carbonara, bacon,        150, g,   key).
ingredient(pasta_carbonara, egg,          2,   pc,  key).
ingredient(pasta_carbonara, parmesan,     80,  g,   key).
ingredient(pasta_carbonara, garlic,       8,   g,   optional).
ingredient(pasta_carbonara, olive_oil,    15,  ml,  key).
ingredient(pasta_carbonara, salt,         1,   tsp, spice).
ingredient(pasta_carbonara, pepper_black, 1,   tsp, spice).

% --- Паста с томатным соусом (2 порции) ---
ingredient(pasta_pomodoro, pasta,        200, g,   key).
ingredient(pasta_pomodoro, tomato,       400, g,   key).
ingredient(pasta_pomodoro, tomato_paste,  30, g,   key).
ingredient(pasta_pomodoro, garlic,        10, g,   key).
ingredient(pasta_pomodoro, olive_oil,     30, ml,  key).
ingredient(pasta_pomodoro, basil,         10, g,   optional).
ingredient(pasta_pomodoro, salt,          1,  tsp, spice).
ingredient(pasta_pomodoro, pepper_black,  1,  tsp, spice).

% --- Ризотто с белыми грибами (2 порции) ---
ingredient(risotto_mushroom, rice,         200, g,   key).
ingredient(risotto_mushroom, porcini,      200, g,   key).
ingredient(risotto_mushroom, onion,         80, g,   key).
ingredient(risotto_mushroom, butter,        40, g,   key).
ingredient(risotto_mushroom, parmesan,      60, g,   key).
ingredient(risotto_mushroom, broth,        700, ml,  key).
ingredient(risotto_mushroom, olive_oil,     15, ml,  optional).
ingredient(risotto_mushroom, salt,           1, tsp, spice).
ingredient(risotto_mushroom, pepper_black,   1, tsp, spice).

% --- Греческий салат (2 порции) ---
ingredient(greek_salad, tomato,      300, g,   key).
ingredient(greek_salad, cucumber,    200, g,   key).
ingredient(greek_salad, bell_pepper, 150, g,   key).
ingredient(greek_salad, onion,        50, g,   optional).
ingredient(greek_salad, feta,        150, g,   key).
ingredient(greek_salad, olive_oil,    40, ml,  key).
ingredient(greek_salad, lemon,        30, ml,  optional).
ingredient(greek_salad, salt,          1, tsp, spice).

% --- Хумус (4 порции) ---
ingredient(hummus, chickpeas, 400, g,   key).
ingredient(hummus, sesame,     60, g,   key).
ingredient(hummus, garlic,     12, g,   key).
ingredient(hummus, lemon,      40, ml,  key).
ingredient(hummus, olive_oil,  50, ml,  key).
ingredient(hummus, cumin,       1, tsp, spice).
ingredient(hummus, salt,        1, tsp, spice).

% --- Суп-пюре из красной чечевицы (4 порции) ---
ingredient(lentil_soup, lentils,   300,  g,   key).
ingredient(lentil_soup, carrot,    150,  g,   key).
ingredient(lentil_soup, onion,     100,  g,   key).
ingredient(lentil_soup, garlic,     10,  g,   optional).
ingredient(lentil_soup, olive_oil,  30,  ml,  key).
ingredient(lentil_soup, water,     1500, ml,  key).
ingredient(lentil_soup, cumin,       1,  tsp, spice).
ingredient(lentil_soup, salt,        1,  tsp, spice).

% --- Лосось, запеченный с лимоном (2 порции) ---
ingredient(baked_salmon, salmon,       400, g,   key).
ingredient(baked_salmon, lemon,         60, ml,  key).
ingredient(baked_salmon, olive_oil,     25, ml,  key).
ingredient(baked_salmon, garlic,        10, g,   optional).
ingredient(baked_salmon, salt,           1, tsp, spice).
ingredient(baked_salmon, pepper_black,   1, tsp, spice).
ingredient(baked_salmon, dill,          15, g,   optional).

% --- Котлеты из курицы (4 порции) ---
ingredient(chicken_cutlets, chicken,       600, g,   key).
ingredient(chicken_cutlets, onion,         100, g,   key).
ingredient(chicken_cutlets, egg,             1, pc,  key).
ingredient(chicken_cutlets, bread,         100, g,   key).
ingredient(chicken_cutlets, milk,          100, ml,  key).
ingredient(chicken_cutlets, sunflower_oil,  40, ml,  key).
ingredient(chicken_cutlets, salt,            1, tsp, spice).
ingredient(chicken_cutlets, pepper_black,    1, tsp, spice).

% --- Говядина, тушеная с овощами (4 порции) ---
ingredient(beef_stew, beef,          800,  g,   key).
ingredient(beef_stew, carrot,        200,  g,   key).
ingredient(beef_stew, onion,         150,  g,   key).
ingredient(beef_stew, tomato_paste,   50,  g,   key).
ingredient(beef_stew, garlic,         12,  g,   optional).
ingredient(beef_stew, sunflower_oil,  30,  ml,  key).
ingredient(beef_stew, water,         600,  ml,  key).
ingredient(beef_stew, bay_leaf,        2,  pc,  spice).
ingredient(beef_stew, salt,            1,  tsp, spice).
ingredient(beef_stew, pepper_black,    1,  tsp, spice).

% --- Рататуй (4 порции) ---
ingredient(ratatouille, eggplant,    400, g,   key).
ingredient(ratatouille, zucchini,    400, g,   key).
ingredient(ratatouille, tomato,      500, g,   key).
ingredient(ratatouille, bell_pepper, 200, g,   key).
ingredient(ratatouille, onion,       150, g,   key).
ingredient(ratatouille, garlic,       15, g,   key).
ingredient(ratatouille, olive_oil,    60, ml,  key).
ingredient(ratatouille, basil,        15, g,   optional).
ingredient(ratatouille, salt,          1, tsp, spice).

% --- Крем-суп из тыквы (4 порции) ---
ingredient(pumpkin_soup, pumpkin,      800,  g,   key).
ingredient(pumpkin_soup, carrot,       150,  g,   key).
ingredient(pumpkin_soup, onion,        100,  g,   key).
ingredient(pumpkin_soup, cream,        150,  ml,  key).
ingredient(pumpkin_soup, garlic,        10,  g,   optional).
ingredient(pumpkin_soup, olive_oil,     25,  ml,  key).
ingredient(pumpkin_soup, water,        800,  ml,  key).
ingredient(pumpkin_soup, salt,           1,  tsp, spice).
ingredient(pumpkin_soup, pepper_black,   1,  tsp, spice).

% --- Овсяноблин (1 порция) ---
ingredient(oat_pancake, oats,   60,  g,   key).
ingredient(oat_pancake, egg,     2,  pc,  key).
ingredient(oat_pancake, milk,   50,  ml,  key).
ingredient(oat_pancake, butter, 10,  g,   key).
ingredient(oat_pancake, salt,    1,  tsp, spice).

% --- Зеленый смузи (1 порция) ---
ingredient(green_smoothie, spinach, 80,  g,   key).
ingredient(green_smoothie, banana,   1,  pc,  key).
ingredient(green_smoothie, apple,  150,  g,   key).
ingredient(green_smoothie, water,  150,  ml,  key).
ingredient(green_smoothie, honey,   10,  g,   optional).

% --- Винегрет (4 порции) ---
ingredient(vinaigrette, beet,          300, g,   key).
ingredient(vinaigrette, potato,        300, g,   key).
ingredient(vinaigrette, carrot,        150, g,   key).
ingredient(vinaigrette, cucumber,      150, g,   key).
ingredient(vinaigrette, onion,          60, g,   optional).
ingredient(vinaigrette, sunflower_oil,  40, ml,  key).
ingredient(vinaigrette, vinegar,        15, ml,  spice).
ingredient(vinaigrette, salt,            1, tsp, spice).

% --- Рис с овощами по-азиатски (2 порции) ---
ingredient(fried_rice_veg, rice,          200, g,   key).
ingredient(fried_rice_veg, bell_pepper,   150, g,   key).
ingredient(fried_rice_veg, carrot,        120, g,   key).
ingredient(fried_rice_veg, onion,          80, g,   key).
ingredient(fried_rice_veg, garlic,         10, g,   optional).
ingredient(fried_rice_veg, soy_sauce,      40, ml,  key).
ingredient(fried_rice_veg, sunflower_oil,  30, ml,  key).
ingredient(fried_rice_veg, sesame,         10, g,   optional).

% --- Шарлотка с яблоками (6 порций) ---
ingredient(apple_charlotte, apple,       600, g,   key).
ingredient(apple_charlotte, wheat_flour, 200, g,   key).
ingredient(apple_charlotte, egg,           4, pc,  key).
ingredient(apple_charlotte, sugar,       180, g,   key).
ingredient(apple_charlotte, butter,       20, g,   optional).

% --- Котлеты из индейки с кабачком (4 порции) ---
ingredient(turkey_cutlets, turkey,       600, g,   key).
ingredient(turkey_cutlets, zucchini,     300, g,   key).
ingredient(turkey_cutlets, egg,            1, pc,  key).
ingredient(turkey_cutlets, onion,         80, g,   key).
ingredient(turkey_cutlets, garlic,        10, g,   optional).
ingredient(turkey_cutlets, olive_oil,     30, ml,  key).
ingredient(turkey_cutlets, salt,           1, tsp, spice).
ingredient(turkey_cutlets, pepper_black,   1, tsp, spice).

% --- Салат из помидоров с базиликом (2 порции) ---
ingredient(tomato_basil_salad, tomato,    400, g,   key).
ingredient(tomato_basil_salad, basil,      15, g,   key).
ingredient(tomato_basil_salad, onion,      50, g,   optional).
ingredient(tomato_basil_salad, olive_oil,  30, ml,  key).
ingredient(tomato_basil_salad, vinegar,    10, ml,  spice).
ingredient(tomato_basil_salad, salt,        1, tsp, spice).

% --- Треска на пару с овощами (2 порции) ---
ingredient(cod_steamed, cod,       400, g,   key).
ingredient(cod_steamed, carrot,    150, g,   key).
ingredient(cod_steamed, zucchini,  200, g,   key).
ingredient(cod_steamed, lemon,      30, ml,  key).
ingredient(cod_steamed, olive_oil,  20, ml,  key).
ingredient(cod_steamed, salt,        1, tsp, spice).
ingredient(cod_steamed, dill,       15, g,   optional).

% --- Салат со шпинатом, сыром и орехом (2 порции) ---
ingredient(spinach_cheese_salad, spinach,   150, g,   key).
ingredient(spinach_cheese_salad, cheese,    120, g,   key).
ingredient(spinach_cheese_salad, walnut,     50, g,   key).
ingredient(spinach_cheese_salad, olive_oil,  30, ml,  key).
ingredient(spinach_cheese_salad, lemon,      20, ml,  optional).
ingredient(spinach_cheese_salad, salt,        1, tsp, spice).

% ---------------------------------------------------------------------
% ТЕХНОЛОГИЧЕСКИЕ ШАГИ
% step(Рецепт, Номер, Описание, Инвентарь)
% Требуемый инвентарь выводится из шагов рекурсивным обходом
% (правило requires_equipment/2 в rules_core.pl), отдельных фактов
% о потребности в инвентаре в базе знаний нет - это исключает
% рассогласование между шагами и перечнем оборудования.
% ---------------------------------------------------------------------
step(borsch, 1, 'Отварить мясной бульон из говядины, снимая пену', pot).
step(borsch, 2, 'Нарезать картофель, капусту, натереть свеклу и морковь', knife).
step(borsch, 3, 'Обжарить лук, морковь и свеклу с томатной пастой', pan).
step(borsch, 4, 'Заложить овощи в бульон, добавить специи и варить до готовности', pot).

step(olivier, 1, 'Отварить картофель, морковь и яйца до готовности', pot).
step(olivier, 2, 'Нарезать все компоненты одинаковыми кубиками', knife).
step(olivier, 3, 'Смешать компоненты со сметаной, посолить и поперчить', bowl).

step(buckwheat_mushroom, 1, 'Промыть крупу и отварить до готовности', pot).
step(buckwheat_mushroom, 2, 'Нарезать грибы и лук', knife).
step(buckwheat_mushroom, 3, 'Обжарить лук и грибы на масле', pan).
step(buckwheat_mushroom, 4, 'Соединить крупу с обжаркой, прогреть', pan).

step(omelette, 1, 'Взбить яйца с молоком и солью', bowl).
step(omelette, 2, 'Натереть сыр', grater).
step(omelette, 3, 'Вылить смесь на разогретую сковороду с маслом, посыпать сыром', pan).

step(shakshuka, 1, 'Нарезать лук, перец и томаты', knife).
step(shakshuka, 2, 'Потушить овощи на масле со специями до густого соуса', pan).
step(shakshuka, 3, 'Сделать углубления в соусе и влить в них яйца, готовить под крышкой', pan).

step(pasta_carbonara, 1, 'Отварить макароны до состояния аль денте', pot).
step(pasta_carbonara, 2, 'Обжарить бекон до хруста', pan).
step(pasta_carbonara, 3, 'Взбить яйца с натертым пармезаном и перцем', bowl).
step(pasta_carbonara, 4, 'Соединить горячие макароны, бекон и яичную смесь вне огня', pan).

step(pasta_pomodoro, 1, 'Отварить макароны', pot).
step(pasta_pomodoro, 2, 'Нарезать томаты и чеснок', knife).
step(pasta_pomodoro, 3, 'Приготовить томатный соус на оливковом масле', pan).
step(pasta_pomodoro, 4, 'Соединить макароны с соусом, добавить базилик', pan).

step(risotto_mushroom, 1, 'Нарезать грибы и лук, подготовить горячий бульон', knife).
step(risotto_mushroom, 2, 'Обжарить лук и грибы на сливочном масле', pan).
step(risotto_mushroom, 3, 'Добавить рис и вливать бульон небольшими порциями, помешивая', pan).
step(risotto_mushroom, 4, 'Снять с огня, вмешать пармезан и дать настояться', pan).

step(greek_salad, 1, 'Нарезать овощи крупными кусками, сыр - кубиками', knife).
step(greek_salad, 2, 'Смешать компоненты, заправить маслом и лимонным соком', bowl).

step(hummus, 1, 'Отварить нут до мягкости', pot).
step(hummus, 2, 'Измельчить нут с кунжутом, чесноком, лимоном и маслом до пасты', blender).
step(hummus, 3, 'Добавить специи и выложить в подачу', bowl).

step(lentil_soup, 1, 'Нарезать лук, морковь и чеснок', knife).
step(lentil_soup, 2, 'Обжарить овощи на масле со зирой', pan).
step(lentil_soup, 3, 'Добавить чечевицу и воду, варить до разваривания', pot).
step(lentil_soup, 4, 'Пробить суп до однородного пюре', blender).

step(baked_salmon, 1, 'Подготовить рыбу, замариновать в лимонном соке с маслом и специями', bowl).
step(baked_salmon, 2, 'Выложить рыбу на противень', baking_tray).
step(baked_salmon, 3, 'Запечь при 200 градусах до готовности', oven).

step(chicken_cutlets, 1, 'Размочить хлеб в молоке', bowl).
step(chicken_cutlets, 2, 'Измельчить курицу и лук, соединить с хлебом и яйцом', blender).
step(chicken_cutlets, 3, 'Сформировать котлеты', bowl).
step(chicken_cutlets, 4, 'Обжарить котлеты с двух сторон до готовности', pan).

step(beef_stew, 1, 'Нарезать мясо и овощи крупными кусками', knife).
step(beef_stew, 2, 'Обжарить мясо до корочки', pan).
step(beef_stew, 3, 'Добавить овощи, томатную пасту, воду и специи', pot).
step(beef_stew, 4, 'Тушить на малом огне до мягкости мяса', pot).

step(ratatouille, 1, 'Нарезать овощи кружками одинаковой толщины', knife).
step(ratatouille, 2, 'Приготовить томатный соус с луком и чесноком', pan).
step(ratatouille, 3, 'Выложить овощи на соус веером в форму', baking_tray).
step(ratatouille, 4, 'Запекать под фольгой при 180 градусах', oven).

step(pumpkin_soup, 1, 'Нарезать тыкву, морковь и лук', knife).
step(pumpkin_soup, 2, 'Обжарить лук, добавить овощи и воду, варить до мягкости', pot).
step(pumpkin_soup, 3, 'Пробить суп блендером и влить сливки', blender).

step(oat_pancake, 1, 'Смешать хлопья, яйца, молоко и соль, дать постоять 5 минут', bowl).
step(oat_pancake, 2, 'Вылить тесто на сковороду с маслом и обжарить с двух сторон', pan).

step(green_smoothie, 1, 'Промыть шпинат, нарезать яблоко и банан', knife).
step(green_smoothie, 2, 'Взбить все компоненты с водой до однородности', blender).

step(vinaigrette, 1, 'Отварить свеклу, картофель и морковь', pot).
step(vinaigrette, 2, 'Остудить и нарезать все овощи кубиком', knife).
step(vinaigrette, 3, 'Смешать, заправить маслом с уксусом и солью', bowl).

step(fried_rice_veg, 1, 'Отварить рис и остудить', pot).
step(fried_rice_veg, 2, 'Нарезать овощи соломкой', knife).
step(fried_rice_veg, 3, 'Обжарить овощи на сильном огне, добавить рис и соевый соус', pan).

step(apple_charlotte, 1, 'Нарезать яблоки ломтиками', knife).
step(apple_charlotte, 2, 'Взбить яйца с сахаром до пышности, ввести муку', mixer).
step(apple_charlotte, 3, 'Выложить яблоки в форму и залить тестом', baking_tray).
step(apple_charlotte, 4, 'Выпекать при 180 градусах около 40 минут', oven).

step(turkey_cutlets, 1, 'Натереть кабачок и отжать лишнюю жидкость', grater).
step(turkey_cutlets, 2, 'Измельчить индейку с луком и чесноком', blender).
step(turkey_cutlets, 3, 'Соединить фарш с кабачком и яйцом, сформировать котлеты', bowl).
step(turkey_cutlets, 4, 'Обжарить котлеты на оливковом масле', pan).

step(tomato_basil_salad, 1, 'Нарезать помидоры и лук', knife).
step(tomato_basil_salad, 2, 'Заправить маслом с уксусом, добавить базилик', bowl).

step(cod_steamed, 1, 'Нарезать овощи, рыбу разделить на порционные куски', knife).
step(cod_steamed, 2, 'Выложить рыбу и овощи в пароварку, сбрызнуть маслом и лимоном', steamer).
step(cod_steamed, 3, 'Готовить на пару 15 минут, посыпать укропом', steamer).

step(spinach_cheese_salad, 1, 'Промыть шпинат, нарезать сыр, подсушить орехи', knife).
step(spinach_cheese_salad, 2, 'Смешать компоненты и заправить маслом с лимоном', bowl).
