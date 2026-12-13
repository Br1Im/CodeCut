export const pilot={slug:'receipt-tomorrow',title:'Чек из завтра',brief:'Ночной принтер печатает чек из завтрашнего дня. Маскот MIDAS поворачивается к камере. Бумага превращается в титр.',shots:[
 {id:'s01',kind:'macro',seconds:4,camera:'push',palette:'amber',text:'03:17 / MIDAS'},
 {id:'s02',kind:'hero',seconds:6,camera:'orbit',palette:'amber',text:'03:17 / MIDAS'},
 {id:'s03',kind:'paper',seconds:4,palette:'amber',text:'03:17'},
 {id:'s04',kind:'title',seconds:4,palette:'amber',text:'MIDAS',secondary:'ЧЕК ИЗ ЗАВТРА'}
]};
export const wheat={slug:'wheat-field',title:'Ветер в пшенице',brief:'Короткая 3D-анимация: взрослая героиня в аниме-стиле среди пшеницы. Мягкое движение камеры, ветра и волос.',shots:[{id:'s01',kind:'wheat',seconds:8,camera:'orbit',palette:'amber',finish:'indigo-print',texture:42,text:'Harvest'}]};

export const cinematicWheat={slug:'wheat-cinematic',title:'Индиго на ветру',brief:'Три настоящих 3D-шота: героиня останавливается среди пшеницы, проводит рукой по колосьям и поворачивается к солнцу. Общее движение ветра связывает склейки.',shots:[
 {id:'s01',kind:'wheat',seconds:3,camera:'wide',palette:'amber',finish:'indigo-print',texture:35,density:1.26,text:'Wheat'},
 {id:'s02',kind:'wheat',seconds:2,camera:'touch',palette:'amber',finish:'indigo-print',texture:32,density:1.26,text:'Wheat'},
 {id:'s03',kind:'wheat',seconds:4,camera:'reaction',palette:'amber',finish:'indigo-print',texture:34,density:1.26,text:'Wheat'}
]};

export const atelierWheat={...cinematicWheat,slug:'wheat-atelier',title:'Соль: ветер и золото',
brief:'Новая авторская героиня в нативном 3D: тёмно-синие волосы, латунные украшения, подвижный шарф и сшитый многослойный костюм. Три шота при низком контровом солнце.',
shots:cinematicWheat.shots.map(s=>({...s,heroine:'atelier',texture:31,density:1.32}))};

export const moneyRain={slug:'money-rain',title:'MIDAS · Денежный дождь',
brief:'Неподвижный маскот в графитовом худи. Чёрная оправа поверх двух купюр, сложенные ладони. Бумага падает в разных планах, шевелится и кувыркается. Медленный наезд и портрет.',
shots:[
 {id:'s01',kind:'cash',seconds:3,camera:'push',palette:'amber',finish:'natural',density:1.26,wind:1,seed:721633,text:'MIDAS'},
 {id:'s02',kind:'cash',seconds:3,camera:'portrait',palette:'amber',finish:'natural',density:1.38,wind:.82,seed:721634,text:'MIDAS'}
]};

export const moneyRainNoir={slug:'money-rain-noir',title:'MIDAS · NOIR',
brief:'Стоящий маскот в тёмном худи. Плотный денежный дождь. Три плана: медленный наезд, деталь и портрет. Свет подчёркивает силуэт и фактуру материалов.',
shots:[
 {id:'s01',kind:'cash',cashStyle:'vault',seconds:3,camera:'push',palette:'amber',finish:'natural',density:1.6,wind:1.28,seed:730101,text:'MIDAS'},
 {id:'s02',kind:'cash',cashStyle:'vault',seconds:2,camera:'detail',palette:'amber',finish:'natural',density:1.52,wind:1.14,seed:730102,text:'MIDAS'},
 {id:'s03',kind:'cash',cashStyle:'vault',seconds:3,camera:'portrait',palette:'amber',finish:'natural',density:1.6,wind:1.31,seed:730103,text:'MIDAS'}
]};
