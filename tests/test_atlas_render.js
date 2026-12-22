const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

class Element {
  constructor(name) {
    this.name = name;
    this.attributes = {};
    this.children = [];
    this.textContent = '';
  }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  getAttribute(name) { return this.attributes[name] ?? null; }
  append(...children) { this.children.push(...children); }
}

const source = fs.readFileSync('src/smoothing/explorer.html', 'utf8');
const script = source.slice(source.indexOf("const svgNamespace="), source.indexOf("let printDataset="));
const context = {
  document: {createElementNS: (_, name) => new Element(name)},
  historyYears: [0, 2, 4], cliopatriaYears: [0, 1, 2, 3, 4],
  modernYears: [0, 1, 2, 3, 4],
  territory: {alpha: ['Alpha', [1, 1, 1]], beta: ['Beta', [3, 3, 3]], zero: ['Zero', [0, 0, 0]]},
  historyGroups: {alpha: 'Region', beta: 'Region', zero: 'Region'},
  combinedAreas: {alpha: ['Alpha combined', [1, 2, 3]], USA: ['United States', [0, 1, 2]]},
  combinedGroups: {alpha: 'Region', USA: 'America'},
  combinedColors: {default: {alpha: '#111111', USA: '#551100'}, provided: {alpha: '#df6438', USA: '#507e50'}},
  countryAreas: {USA: ['United States', [1, 2, 3, 4, 5]]},
  countryPeople: {USA: ['United States', [10, 20, 30, 40, 50]]},
  regions: {USA: 'America'},
  population: {2: {alpha: ['Alpha', 4, 6], beta: ['Beta', 10, 10]}},
  cliopatriaData: {'clio:Alpha': ['Alpha', [1, 1, 2, 0, 0]]},
  cliopatriaIndividualData: {'clio:Alpha': ['Alpha', [1, 1, 2, 0, 0]]},
  cliopatriaGroups: {'clio:Alpha': 'Unspecified'},
  colors: {alpha: '#111111', beta: '#222222', zero: '#333333', 'clio:Alpha': '#444444', USA: '#551100'},
  providedColors: {alpha: '#df6438', beta: '#507e50', zero: '#829c99', 'clio:Alpha': '#e2cc67', USA: '#507e50'},
  atlas: {events: [], periodNames: []},
  atlasFontData: {bodoni: '', cinzel: '', poster: '', condensed: ''},
  atlasFontLicenses: {},
  counts: {1: 2, 2: 4, 3: 6, 4: 8},
  ctx: {measureText: value => ({width: value.length * 2})},
  last: 4, first: 0,
  yearText: year => String(year),
  overlaps: (one, two) => one.left < two.right && one.right > two.left && one.top < two.bottom && one.bottom > two.top,
  XMLSerializer: class { serializeToString() { return '<svg/>'; } },
  Blob,
  URL: {createObjectURL: () => 'blob:test', revokeObjectURL: () => {}},
  setTimeout: () => {},
};
let downloaded;
context.document.createElement = () => ({click() { downloaded = this.download; }});
vm.createContext(context);
vm.runInContext(source.slice(source.indexOf('function hslOf('), source.indexOf('const providedColors=')), context);
vm.runInContext(script, context);

function find(element, predicate) {
  return [element, ...element.children.flatMap(child => find(child, predicate))].filter(predicate);
}
function options(extra = {}) {
  return {
    startYear: 0, endYear: 4, widthMm: 914, heightMm: 610, palette: 'default',
    textOrientation: 'horizontal', timeOrientation: 'horizontal', scale: 'amount', axis:'linear',
    eventLayers: {regional: false, warsAndBattles: false, other: false},
    ...extra,
  };
}
function firstPath(svg) {
  return find(svg, element => element.name === 'path' && element.getAttribute('class') === 'area')[0].getAttribute('d');
}
function firstY(path) { return Number(/^M[-\d.]+,([-\d.]+)/.exec(path)[1]); }

test('share uses only selected series and handles zero totals', () => {
  const all = context.buildAtlasSvg(options({scale: 'share', selectedKeys: ['alpha', 'beta']}));
  const one = context.buildAtlasSvg(options({scale: 'share', selectedKeys: ['alpha']}));
  const zero = context.buildAtlasSvg(options({scale: 'share', selectedKeys: ['zero']}));
  assert.equal(firstY(firstPath(all)), 363.5);
  assert.equal(firstY(firstPath(one)), 68);
  assert.equal(firstY(firstPath(zero)), 462);
  assert.doesNotMatch(firstPath(zero), /NaN|Infinity/);
});

test('combined history and modern series render their selected data and colors', () => {
  const svg = context.buildAtlasSvg(options({dataset: 'combined', selectedKeys: ['USA']}));
  const areas = find(svg, element => element.getAttribute('class') === 'area');
  assert.equal(areas.length, 1);
  assert.equal(areas[0].getAttribute('data-lineage'), 'USA');
  assert.equal(areas[0].getAttribute('fill'), '#551100');
});

test('polity display names remove only enclosing parentheses', () => {
  assert.equal(context.displayPolityName('(Russian Federation)'), 'Russian Federation');
  assert.equal(context.displayPolityName('Russian Federation (modern)'), 'Russian Federation (modern)');
  assert.equal(context.displayPolityName('(A) (B)'), '(A) (B)');
  assert.equal(context.displayPolityName('((A (B)))'), 'A (B)');
  assert.equal(context.displayPolityName('()'), '()');
});

test('SVG polity titles use cleaned names while keeping source identifiers', () => {
  const previous = context.cliopatriaData['clio:Alpha'][0];
  context.cliopatriaData['clio:Alpha'][0] = '(Alpha)';
  try {
    const svg=context.buildAtlasSvg(options({dataset:'cliopatria', selectedKeys:['clio:Alpha']}));
    const path=find(svg, element=>element.getAttribute('class')==='area')[0];
    assert.equal(path.getAttribute('data-lineage'),'clio:Alpha');
    assert.equal(path.children[0].textContent,'Alpha');
  } finally { context.cliopatriaData['clio:Alpha'][0]=previous; }
});

test('a polity with disconnected periods has one printed name', () => {
  const raw=context.cliopatriaData['clio:Alpha'], individual=context.cliopatriaIndividualData['clio:Alpha'];
  const years=context.cliopatriaYears, last=context.last;
  context.cliopatriaYears=Array.from({length:21},(_,index)=>index);
  context.last=20;
  const values=context.cliopatriaYears.map(year=>year<=6 || year>=14 ? 1 : 0);
  context.cliopatriaData['clio:Alpha']=['Alpha',values];
  context.cliopatriaIndividualData['clio:Alpha']=['Alpha',values];
  try {
    const svg=context.buildAtlasSvg(options({dataset:'cliopatria',selectedKeys:['clio:Alpha'],endYear:20,cornerRounding:0}));
    assert.equal(find(svg,element=>element.getAttribute('class')==='atlas-label polity' &&
      element.getAttribute('data-label')==='Alpha').length,1);
    assert.equal(find(svg,element=>element.getAttribute('class')==='area').length,2);
  } finally {
    context.cliopatriaData['clio:Alpha']=raw; context.cliopatriaIndividualData['clio:Alpha']=individual;
    context.cliopatriaYears=years; context.last=last;
  }
});

test('polity labels favor wider sections over the first available midpoint', () => {
  const previous=context.countryAreas.USA, years=context.modernYears, last=context.last;
  context.modernYears=Array.from({length:9},(_,index)=>index);
  context.last=8;
  context.countryAreas.USA=['United States',[1,1,1,1,1,10,10,10,10]];
  try {
    const svg=context.buildAtlasSvg(options({dataset:'modern',selectedKeys:['USA'],endYear:8,cornerRounding:0}));
    const label=find(svg,element=>element.getAttribute('class')==='atlas-label polity')[0];
    assert.ok(label);
    assert.ok(Number(find(label,element=>element.name==='text')[0].getAttribute('x'))>600);
  } finally { context.countryAreas.USA=previous; context.modernYears=years; context.last=last; }
});

test('poster credits identify the dataset and project in both orientations and snapshots', () => {
  for (const extra of [
    {dataset:'cliopatria',selectedKeys:['clio:Alpha'],timeOrientation:'horizontal'},
    {dataset:'cliopatria',selectedKeys:['clio:Alpha'],timeOrientation:'vertical',widthMm:500,heightMm:2000},
    {dataset:'modern',selectedKeys:['USA']},
    {dataset:'snapshot',snapshotYear:2,selectedKeys:['alpha']},
  ]) {
    const svg=context.buildAtlasSvg(options(extra));
    const credit=find(svg,element=>element.getAttribute('class')==='poster-credit')[0];
    assert.ok(credit);
    assert.match(credit.textContent,/github\.com\/abacaxineraa\/timelines/);
    assert.match(credit.textContent,extra.dataset==='cliopatria' ? /Cliopatria.*CC BY 4\.0/ :
      extra.dataset==='modern' ? /World Bank/ : /Wikipedia/);
    assert.equal(credit.getAttribute('text-anchor'),'end');
    assert.ok(Number(credit.getAttribute('y'))>Number(svg.getAttribute('height').replace('mm',''))-25);
  }
});

test('historical event text is less opaque than civilization names', () => {
  context.atlas.events.push({id:'mapped-opacity',layer:'regional',label:'Event',startYear:1,endYear:2,
    regionGroup:'Region',sourceSections:[],sourceCells:[]});
  try {
    const svg=context.buildAtlasSvg(options({selectedKeys:['alpha'],eventLayers:{
      regional:true,warsAndBattles:false,other:false,
    }}));
    const event=find(svg,element=>element.getAttribute('class')==='atlas-label event')[0];
    const polity=find(svg,element=>element.getAttribute('class')==='atlas-label polity')[0];
    assert.ok(event && polity);
    const opacity=Number(event.getAttribute('opacity'));
    assert.ok(opacity>0 && opacity<1);
    assert.equal(polity.getAttribute('opacity'),null);
  } finally { context.atlas.events.pop(); }
});

test('small African bands are labeled as other African states', () => {
  const plan=context.smallAtlasPlan([
    {key:'one',region:'Egypt & Africa',peak:1,present:true},
    {key:'two',region:'Egypt & Africa',peak:1,present:true},
  ],2);
  assert.equal(plan.get('one').label,'Other states · Africa');
});

test('event credits name World History Encyclopedia for every timeline dataset', () => {
  for (const extra of [
    {dataset:'cliopatria',selectedKeys:['clio:Alpha']},
    {dataset:'modern',selectedKeys:['USA']},
    {selectedKeys:['alpha']},
    {dataset:'combined',selectedKeys:['alpha']},
  ]) {
    const svg=context.buildAtlasSvg(options({...extra,eventLayers:{
      regional:true,warsAndBattles:false,other:false,
    }}));
    const credit=find(svg,element=>element.getAttribute('class')==='poster-credit')[0];
    assert.match(credit.textContent,/Events: World History Encyclopedia/);
    assert.doesNotMatch(credit.textContent,/Events: Histomap/);
  }
});

test('mixed orientation wraps a two-word polity name before rotating it', () => {
  const previous=context.countryAreas.USA;
  context.countryAreas.USA=['Afsharid Iran',[1,1,1,1,1]];
  context.countryAreas.TEST=['Other',[20,20,20,20,20]];
  context.regions.TEST='Region';
  try {
    const svg=context.buildAtlasSvg(options({dataset:'modern',selectedKeys:['USA','TEST'],scale:'share',
      widthMm:500,heightMm:2000,timeOrientation:'vertical',textOrientation:'mixed',cornerRounding:0}));
    const label=find(svg,element=>element.getAttribute('class')==='atlas-label polity' &&
      element.getAttribute('data-label')==='Afsharid Iran')[0];
    assert.ok(label);
    const text=find(label,element=>element.name==='text')[0];
    assert.match(text.getAttribute('transform'),/^rotate/);
    assert.deepEqual(text.children.map(line=>line.textContent),['Afsharid','Iran']);
  } finally { context.countryAreas.USA=previous; delete context.countryAreas.TEST; delete context.regions.TEST; }
});

test('a barely fitting polity name wraps when the second line makes more room', () => {
  const previous=context.countryAreas.USA;
  context.countryAreas.USA=['Afsharid Iran',[1,1,1,1,1]];
  context.countryAreas.TEST=['Other',[14,14,14,14,14]];
  context.regions.TEST='Region';
  try {
    const svg=context.buildAtlasSvg(options({dataset:'modern',selectedKeys:['USA','TEST'],scale:'share',
      widthMm:500,heightMm:2000,timeOrientation:'vertical',textOrientation:'mixed',cornerRounding:0}));
    const label=find(svg,element=>element.getAttribute('class')==='atlas-label polity' &&
      element.getAttribute('data-label')==='Afsharid Iran')[0];
    assert.ok(label);
    assert.deepEqual(find(label,element=>element.name==='text')[0].children.map(line=>line.textContent),
      ['Afsharid','Iran']);
  } finally { context.countryAreas.USA=previous; delete context.countryAreas.TEST; delete context.regions.TEST; }
});

test('wrapped polity names omit a separator at either side of the line break', () => {
  const previous=context.countryAreas.USA;
  context.countryAreas.TEST=['Other',[13,13,13,13,13]];
  context.regions.TEST='Region';
  try {
    for (const [name,lines] of [
      ['Other states · Africa',['Other states','Africa']],
      ['Other states · South America',['Other states','South America']],
    ]) {
      context.countryAreas.USA=[name,[1,1,1,1,1]];
      const svg=context.buildAtlasSvg(options({dataset:'modern',selectedKeys:['USA','TEST'],scale:'share',
        widthMm:500,heightMm:2000,timeOrientation:'vertical',textOrientation:'horizontal',cornerRounding:0}));
      const label=find(svg,element=>element.getAttribute('class')==='atlas-label polity' &&
        element.getAttribute('data-label')===name)[0];
      assert.ok(label);
      assert.deepEqual(find(label,element=>element.name==='text')[0].children.map(line=>line.textContent),lines);
    }
  } finally { context.countryAreas.USA=previous; delete context.countryAreas.TEST; delete context.regions.TEST; }
});

test('polity and event labels never shrink below half the date text size', () => {
  const previous=context.countryAreas.USA;
  context.countryAreas.USA=['United States',[1,1,1,1,1]];
  context.countryAreas.TEST=['Testland',[.007,.007,.007,.007,.007]];
  context.regions.TEST='America';
  try {
    const svg=context.buildAtlasSvg(options({dataset:'modern',selectedKeys:['USA','TEST'],scale:'share',
      widthMm:500,heightMm:2000,timeOrientation:'vertical',textOrientation:'mixed'}));
    const date=find(svg,element=>element.getAttribute('class')==='date-tick')[0];
    const minimum=Number(date.getAttribute('font-size'))/2;
    for (const label of find(svg,element=>['atlas-label polity','atlas-label event'].includes(element.getAttribute('class')))) {
      const text=find(label,element=>element.name==='text')[0];
      assert.ok(Number(text.getAttribute('font-size'))>=minimum);
    }
    assert.match(svg.getAttribute('data-crowded-labels'),/Testland/);
  } finally { context.countryAreas.USA=previous; delete context.countryAreas.TEST; delete context.regions.TEST; }
});

test('optional date gridlines cross the plot at each tick in either orientation', () => {
  for (const timeOrientation of ['horizontal','vertical']) {
    const dimensions=timeOrientation==='vertical' ? {widthMm:500,heightMm:2000} : {};
    for (const preview of [false,true]) {
      const config=options({...dimensions,timeOrientation,preview,selectedKeys:['alpha']});
      const off=context.buildAtlasSvg(config);
      assert.equal(find(off,element=>element.getAttribute('class')==='date-grid').length,0);
      const svg=context.buildAtlasSvg({...config,showGrid:true});
      const grid=find(svg,element=>element.getAttribute('class')==='date-grid');
      const dates=find(svg,element=>element.getAttribute('class')==='date-tick');
      const border=find(svg,element=>element.getAttribute('class')==='plot-border')[0];
      assert.ok(grid.length>0);
      assert.equal(grid.length,dates.length);
      grid.forEach((line,index)=>{
        assert.equal(line.getAttribute('x1'),dates[index].getAttribute('x'));
        assert.equal(line.getAttribute('x2'),dates[index].getAttribute('x'));
        assert.equal(Number(line.getAttribute('y1')),Number(border.getAttribute('y')));
        assert.equal(Number(line.getAttribute('y2')),Number(border.getAttribute('y'))+Number(border.getAttribute('height')));
      });
    }
  }
});

test('polity text leaves room against the band boundaries', () => {
  const previous=context.territory.beta;
  context.territory.beta=['Beta',[55,55,55]];
  try {
    const svg=context.buildAtlasSvg(options({selectedKeys:['alpha','beta'],cornerRounding:0}));
    const area=find(svg,element=>element.getAttribute('class')==='area' &&
      element.getAttribute('data-lineage')==='alpha')[0];
    const label=find(svg,element=>element.getAttribute('class')==='atlas-label polity' &&
      element.getAttribute('data-label')==='Alpha')[0];
    assert.ok(label);
    const text=find(label,element=>element.name==='text')[0];
    const room=Number(text.getAttribute('y'))-firstY(area.getAttribute('d'))-
      Number(text.getAttribute('font-size'))*1.05/2;
    assert.ok(room>=.9,`expected at least .9mm, got ${room}`);
  } finally { context.territory.beta=previous; }
});

test('mapped Mediterranean and Mesopotamian events appear in matching Cliopatria regions', () => {
  const group=context.cliopatriaGroups['clio:Alpha'];
  try {
    for (const [sourceGroup,targetGroup] of [
      ['Rome, Greece & Mediterranean','Europe'],
      ['Mesopotamia & Levant','Islamic world'],
    ]) {
      context.cliopatriaGroups['clio:Alpha']=targetGroup;
      context.atlas.events.push({id:'mapped-event',layer:'regional',label:'Event',startYear:1,endYear:2,
        regionGroup:sourceGroup,sourceSections:[],sourceCells:[]});
      const svg=context.buildAtlasSvg(options({dataset:'cliopatria',selectedKeys:['clio:Alpha'],names:false,
        eventLayers:{regional:true,warsAndBattles:false,other:false}}));
      assert.ok(find(svg,element=>element.getAttribute('class')==='atlas-label event').length);
      context.atlas.events.pop();
    }
  } finally { context.cliopatriaGroups['clio:Alpha']=group; }
});

test('a known battle is mapped geographically even when its source section is global', () => {
  const group=context.cliopatriaGroups['clio:Alpha'];
  context.cliopatriaGroups['clio:Alpha']='Islamic world';
  context.atlas.events.push({id:'battle-of-megiddo',layer:'wars_and_battles',label:'Battle of Megiddo',
    startYear:1,endYear:2,regionGroup:'global',sourceSections:['WARS AND BATTLES'],sourceCells:[]});
  try {
    const svg=context.buildAtlasSvg(options({dataset:'cliopatria',selectedKeys:['clio:Alpha'],names:false,
      eventLayers:{regional:false,warsAndBattles:true,other:false}}));
    assert.ok(find(svg,element=>element.getAttribute('class')==='atlas-label event').length);
  } finally { context.cliopatriaGroups['clio:Alpha']=group; context.atlas.events.pop(); }
});

test('an event can move a modest distance from its year to find a region', () => {
  const previous=context.territory.alpha, years=context.historyYears, last=context.last;
  context.historyYears=Array.from({length:101},(_,index)=>index);
  context.last=100;
  context.territory.alpha=['Alpha',context.historyYears.map(year=>year>=6 && year<=20 ? 1 : 0)];
  context.atlas.events.push({id:'shifted',layer:'regional',label:'Event',startYear:2,endYear:2,
    regionGroup:'Region',sourceSections:[],sourceCells:[]});
  try {
    const svg=context.buildAtlasSvg(options({endYear:100,selectedKeys:['alpha'],cornerRounding:0,names:false,
      eventLayers:{regional:true,warsAndBattles:false,other:false}}));
    const event=find(svg,element=>element.getAttribute('class')==='atlas-label event')[0];
    assert.ok(event);
    assert.match(event.children[0].textContent,/2/);
  } finally {
    context.territory.alpha=previous; context.historyYears=years; context.last=last; context.atlas.events.pop();
  }
});

test('an event is not placed decades beyond its date just to find space', () => {
  const previous=context.territory.alpha, years=context.historyYears, last=context.last;
  context.historyYears=Array.from({length:1001},(_,index)=>index);
  context.last=1000;
  context.territory.alpha=['Alpha',context.historyYears.map(year=>year>=40 && year<=60 ? 1 : 0)];
  context.atlas.events.push({id:'far',layer:'regional',label:'Event',startYear:2,endYear:2,
    regionGroup:'Region',sourceSections:[],sourceCells:[]});
  try {
    const svg=context.buildAtlasSvg(options({endYear:1000,selectedKeys:['alpha'],cornerRounding:0,names:false,
      eventLayers:{regional:true,warsAndBattles:false,other:false}}));
    assert.equal(find(svg,element=>element.getAttribute('class')==='atlas-label event').length,0);
    assert.match(svg.getAttribute('data-crowded-labels'),/Event/);
  } finally {
    context.territory.alpha=previous; context.historyYears=years; context.last=last; context.atlas.events.pop();
  }
});

test('Russian successor polities remain adjacent within their region', () => {
  const keys = ['clio:Tsardom of Russia', 'clio:Other', 'clio:Russian Empire', 'clio:Russian Federation'];
  const groups = Object.fromEntries(keys.map(key => [key, 'Russia']));
  const ordered = Array.from(context.orderAtlasKeys(keys, groups));
  assert.deepEqual(ordered.slice(0, 3), ['clio:Tsardom of Russia', 'clio:Russian Empire', 'clio:Russian Federation']);
});

test('regional aggregation sums only selected polity series', () => {
  const grouped = context.aggregateAtlasLayers([
    {key:'alpha',values:[1,2]}, {key:'beta',values:[3,4]},
    {key:'gamma',values:[7,8]},
  ], {alpha:'Africa',beta:'Africa',gamma:'Europe'});
  assert.deepEqual(Array.from(grouped, layer=>[layer.region,...layer.values]), [
    ['Africa',4,6], ['Europe',7,8],
  ]);
});

test('small-band grouping uses maximum displayed width and preserves regional totals', () => {
  const layers=[
    {key:'large',values:[90,0,90]},
    {key:'small-a',values:[1,1,1]},
    {key:'small-b',values:[1,1,1]},
    {key:'peak',values:[0,20,0]},
    {key:'elsewhere',values:[1,1,1]},
  ];
  const groups={large:'Europe','small-a':'Europe','small-b':'Europe',peak:'Europe',elsewhere:'Americas'};
  const plan=context.smallAtlasPlan(context.smallAtlasPeaks(layers,groups,'amount',1,1),2);
  const grouped=context.mergeSmallAtlasLayers(layers,plan);
  assert.deepEqual(Array.from(grouped, x=>[x.key,x.label || '',...x.values]), [
    ['large','',90,0,90],
    ['small-a','Other European states',2,2,2],
    ['peak','',0,20,0],
    ['elsewhere','',1,1,1],
  ]);
  const sharePlan=context.smallAtlasPlan(context.smallAtlasPeaks(layers,groups,'share',1,1),2);
  assert.equal(sharePlan.size,0);
});

test('small-band threshold is strict and ignores empty series', () => {
  const layers=[
    {key:'large',values:[96]},
    {key:'edge-a',values:[2]},
    {key:'edge-b',values:[2]},
    {key:'zero',values:[0]},
  ];
  const peaks=context.smallAtlasPeaks(layers,{large:'Europe','edge-a':'Europe','edge-b':'Europe',zero:'Europe'},'share',1,1);
  assert.equal(context.smallAtlasPlan(peaks,2).size,0);
  assert.equal(context.smallAtlasPlan(peaks,2.1).size,2);
});

test('small-band classification samples the selected endpoints and every interior year', () => {
  const layers=[{key:'one',values:[0,10,0]}];
  const sampled=context.atlasRangeSamples(layers,[0,2,4],1,3,false);
  assert.deepEqual(Array.from(sampled[0].values),[5,10,5]);
  const stepped=context.atlasRangeSamples(layers,[0,2,4],1,3,true);
  assert.deepEqual(Array.from(stepped[0].values),[0,10,10]);
});

test('small-band classification uses only the selected years', () => {
  const layers=[
    {key:'major',values:[100,100,100]},
    {key:'one',values:[1,1,10]},
    {key:'two',values:[1,1,1]},
  ];
  const groups={major:'Europe',one:'Europe',two:'Europe'};
  const plan=(end)=>context.smallAtlasPlan(context.smallAtlasPeaksForRange(layers,groups,[0,2,4],0,end,'share',1,1,false),2);
  assert.equal(plan(2).size,2);
  assert.equal(plan(4).size,0);
});

test('chart small-band grouping uses the actual absolute-axis maximum', () => {
  const series={
    major:[98,49,98], one:[1,1,1], two:[1,1,1],
  };
  const groups={major:'Europe',one:'Europe',two:'Europe'};
  const noop=()=>{};
  const env={
    state:{start:1,end:3,modern:false,combined:false,radius:0,grouping:'small',scale:'amount',
      smallThreshold:1.1,axis:'linear',names:false,cornerRounding:0,eventLayers:{}},
    first:0,step:2,years:[0,2,4],left:0,right:100,topY:0,bottom:100,isVertical:false,gutter:64,
    visible:Object.keys(series),data:()=>series,groupMap:()=>groups,smoothed:key=>series[key],
    timeAt:pixel=>1+pixel/50,xYear:year=>(year-1)*50,percent:()=>false,chartSmallCache:{},
    smallAtlasPeaksForRange:context.smallAtlasPeaksForRange,smallAtlasPlan:context.smallAtlasPlan,
    mergeSmallAtlasLayers:context.mergeSmallAtlasLayers,
    ctx:{save:noop,beginPath:noop,rect:noop,clip:noop,restore:noop,fill:noop,fillRect:noop},
    Path2D:class {lineTo(){} closePath(){}}, logical:noop,text:noop,yearText:String,
    colorOf:()=> '#000',hitRows:[],plotColumns:[],
  };
  const start=source.indexOf('function drawArea()');
  const end=source.indexOf('\nfunction ',start+1);
  vm.runInNewContext(source.slice(start,end)+'\ndrawArea();',env);
  assert.deepEqual(Array.from(env.hitRows, row=>row.region || row.key),['major','Other European states']);
});

test('Cliopatria aggregate replaces selected members only during their membership', () => {
  const raw = {
    'clio:Empire': ['Empire', [2,2,2,2,2]],
    'clio:(Empire)': ['(Empire)', [0,5,5,0,0]],
    'clio:Other': ['Other', [1,1,1,1,1]],
  };
  const individual = {
    'clio:Empire': ['Empire', [1,1,1,1,1]],
    'clio:Other': ['Other', [1,1,1,1,1]],
  };
  const memberships = {Empire: [[1,2,'(Empire)']]};
  const selected = Object.keys(raw);
  const grouped = context.groupCliopatriaSeries(raw, individual, memberships, selected, 'aggregates', 0);
  assert.deepEqual(Array.from(grouped['clio:Empire'][1]), [0,0,0,0,0]);
  assert.deepEqual(Array.from(grouped['clio:(Empire)'][1]), [1,5,5,1,1]);
  const withoutParent = context.groupCliopatriaSeries(raw, individual, memberships, ['clio:Empire'], 'aggregates', 0);
  assert.deepEqual(Array.from(withoutParent['clio:Empire'][1]), [1,1,1,1,1]);
  const separate = context.groupCliopatriaSeries(raw, individual, memberships, selected, 'individual', 0);
  assert.deepEqual(Object.keys(separate).sort(), ['clio:Empire','clio:Other']);
});

test('Cliopatria hides nested members when their selected ancestor is present', () => {
  const raw = {
    'clio:Kingdom': ['Kingdom', [1,1,1,1,1]],
    'clio:(Empire)': ['(Empire)', [2,2,2,2,2]],
    'clio:(Super Empire)': ['(Super Empire)', [0,3,3,0,0]],
  };
  const individual = {'clio:Kingdom': raw['clio:Kingdom']};
  const memberships = {
    Kingdom: [[0,4,'(Empire)']],
    '(Empire)': [[1,2,'(Super Empire)']],
  };
  const grouped = context.groupCliopatriaSeries(raw, individual, memberships,
    ['clio:Kingdom','clio:(Super Empire)'], 'aggregates', 0);
  assert.deepEqual(Array.from(grouped['clio:Kingdom'][1]), [1,0,0,1,1]);
});

test('switching to aggregate grouping does not add excluded members through a parent', () => {
  const raw={'clio:A':['A',[]], 'clio:B':['B',[]], 'clio:(Empire)':['(Empire)',[]]};
  const individual={'clio:A':raw['clio:A'], 'clio:B':raw['clio:B']};
  const memberships={A:[[0,2,'(Empire)']], B:[[0,2,'(Empire)']]};
  assert.deepEqual(Array.from(context.cliopatriaAggregateSelection(raw,individual,memberships,['clio:A'])), ['clio:A']);
  assert.deepEqual(Array.from(context.cliopatriaAggregateSelection(raw,individual,memberships,['clio:A','clio:B'])),
    ['clio:A','clio:B','clio:(Empire)']);
});

test('SVG grouping switches between individuals, regions and aggregate empires', () => {
  const raw=context.cliopatriaData, individual=context.cliopatriaIndividualData;
  const groups=context.cliopatriaGroups;
  raw['clio:(Alpha)']=['(Alpha)',[2,2,2,2,2]];
  groups['clio:(Alpha)']='Unspecified';
  context.atlas.cliopatriaMemberships={Alpha:[[0,2,'(Alpha)']]};
  try {
    const selectedKeys=['clio:Alpha','clio:(Alpha)'];
    const render=grouping=>context.buildAtlasSvg(options({dataset:'cliopatria', selectedKeys, grouping}));
    const paths=svg=>find(svg, element=>element.getAttribute('class')==='area');
    assert.deepEqual(paths(render('individual')).map(path=>path.getAttribute('data-lineage')), ['clio:Alpha']);
    assert.deepEqual(paths(render('aggregates')).map(path=>path.getAttribute('data-lineage')), ['clio:(Alpha)']);
    assert.equal(paths(render('regional')).length, 1);
  } finally {
    delete raw['clio:(Alpha)'];
    delete groups['clio:(Alpha)'];
    delete context.atlas.cliopatriaMemberships;
  }
});

test('SVG combines only small selected bands and labels the regional result', () => {
  const raw=context.territory, groups=context.historyGroups;
  raw.big=['Big',[98,98,98]];
  groups.big='Region';
  const old=raw.beta[1];
  raw.beta[1]=[1,1,1];
  try {
    const svg=context.buildAtlasSvg(options({grouping:'small',smallThreshold:2,
      selectedKeys:['alpha','beta','big'],scale:'share'}));
    const areas=find(svg, element=>element.getAttribute('class')==='area');
    assert.equal(areas.length,2);
    assert.deepEqual(areas.map(path=>path.children[0].textContent),['Other states · Region','Big']);
  } finally {
    raw.beta[1]=old;
    delete raw.big;
    delete groups.big;
  }
});

test('SVG small-band thresholds account for the selected moving average', () => {
  const raw=context.territory, groups=context.historyGroups, oldAlpha=raw.alpha[1], oldBeta=raw.beta[1];
  raw.alpha[1]=[0,5,0]; raw.beta[1]=[1,1,1];
  raw.big=['Big',[95,95,95]]; groups.big='Region';
  try {
    const render=smoothRadius=>context.buildAtlasSvg(options({grouping:'small',smallThreshold:2,
      selectedKeys:['alpha','beta','big'],scale:'share',smoothRadius}));
    const titles=svg=>find(svg,e=>e.getAttribute('class')==='area').map(path=>path.children[0].textContent);
    assert.deepEqual(titles(render(0)),['Alpha','Beta','Big']);
    assert.deepEqual(titles(render(2)),['Other states · Region','Big']);
  } finally {
    raw.alpha[1]=oldAlpha; raw.beta[1]=oldBeta;
    delete raw.big; delete groups.big;
  }
});

test('small-band SVG grouping retains the aggregate instead of its duplicate member', () => {
  const raw=context.cliopatriaData, individual=context.cliopatriaIndividualData, groups=context.cliopatriaGroups;
  const previous=raw['clio:Alpha'];
  raw['clio:Alpha']=['Alpha',[1,1,1,1,1]];
  raw['clio:(Alpha)']=['(Alpha)',[100,100,100,100,100]];
  raw['clio:Minor']=['Minor',[1,1,1,1,1]];
  raw['clio:Tiny']=['Tiny',[1,1,1,1,1]];
  individual['clio:Minor']=raw['clio:Minor'];
  individual['clio:Tiny']=raw['clio:Tiny'];
  for (const key of Object.keys(raw)) groups[key]='Europe';
  context.atlas.cliopatriaMemberships={Alpha:[[0,4,'(Alpha)']]};
  try {
    const svg=context.buildAtlasSvg(options({dataset:'cliopatria', grouping:'small',smallThreshold:2,
      selectedKeys:Object.keys(raw),scale:'share'}));
    const areas=find(svg, element=>element.getAttribute('class')==='area');
    assert.deepEqual(areas.map(path=>path.children[0].textContent).sort(),['Alpha','Other European states']);
  } finally {
    raw['clio:Alpha']=previous;
    for (const key of ['clio:(Alpha)','clio:Minor','clio:Tiny']) {
      delete raw[key]; delete individual[key]; delete groups[key];
    }
    groups['clio:Alpha']='Unspecified';
    delete context.atlas.cliopatriaMemberships;
  }
});

test('small-band preview and download both account for peaks between preview samples', () => {
  const originalYears=context.historyYears, raw=context.territory, groups=context.historyGroups;
  context.historyYears=Array.from({length:301},(_,i)=>i);
  const spike=Array(301).fill(1); spike[151]=10;
  for (const [key,values] of Object.entries({spike,minor1:Array(301).fill(1),
    minor2:Array(301).fill(1),major:Array(301).fill(100)})) {
    raw[key]=[key,values]; groups[key]='Europe';
  }
  try {
    const selectedKeys=['spike','minor1','minor2','major'];
    const render=preview=>context.buildAtlasSvg(options({startYear:0,endYear:300,selectedKeys,
      grouping:'small',smallThreshold:2,scale:'share',preview}));
    const titles=svg=>find(svg, e=>e.getAttribute('class')==='area').map(path=>path.children[0].textContent);
    assert.deepEqual(titles(render(true)),['spike','Other European states','major']);
    assert.deepEqual(titles(render(false)),['spike','Other European states','major']);
  } finally {
    context.historyYears=originalYears;
    for (const key of ['spike','minor1','minor2','major']) {delete raw[key]; delete groups[key];}
  }
});

test('SVG reports when selection has no polities in the chosen grouping', () => {
  context.cliopatriaData['clio:(Alpha)']=['(Alpha)',[1,1,1,1,1]];
  context.cliopatriaGroups['clio:(Alpha)']='Unspecified';
  try {
    assert.throws(() => context.buildAtlasSvg(options({
      dataset:'cliopatria', selectedKeys:['clio:(Alpha)'], grouping:'individual',
    })), /no selected polities/i);
  } finally {
    delete context.cliopatriaData['clio:(Alpha)'];
    delete context.cliopatriaGroups['clio:(Alpha)'];
  }
});

test('regional SVG groups selected bands and keeps their total share', () => {
  const svg=context.buildAtlasSvg(options({selectedKeys:['alpha','beta'], aggregateRegions:true, scale:'share'}));
  const paths=find(svg, element=>element.getAttribute('class')==='area');
  assert.equal(paths.length,1);
  assert.equal(firstY(paths[0].getAttribute('d')),68);
  assert.equal(paths[0].children[0].textContent,'Region');
});

test('modern population is plotted and identified as population', () => {
  const svg = context.buildAtlasSvg(options({dataset: 'modern', metric: 'population', selectedKeys: ['USA']}));
  assert.equal(find(svg, element => element.getAttribute('class') === 'area').length, 1);
  assert.ok(find(svg, element => element.name === 'text' && /population/i.test(element.textContent)).length);
});

test('modern unsmoothed print preserves annual step changes', () => {
  const svg = context.buildAtlasSvg(options({
    dataset: 'modern', selectedKeys: ['USA'], smoothRadius: 0, cornerRounding: 0,
  }));
  assert.match(firstPath(svg), /H[-\d.]+V[-\d.]+/);
});

test('modern step values do not interpolate at event dates', () => {
  context.atlas.events.push({id:'fractional',layer:'regional',label:'Event',startYear:1,endYear:2,
    regionGroup:'America',sourceSections:[],sourceCells:[]});
  try {
    const svg=context.buildAtlasSvg(options({dataset:'modern',selectedKeys:['USA'],smoothRadius:0,cornerRounding:0,
      eventLayers:{regional:true,warsAndBattles:false,other:false}}));
    const path=firstPath(svg);
    assert.match(path,/H384\.556V304\.4H486\.845V225\.6/);
  } finally { context.atlas.events.pop(); }
});

test('historical population snapshot shows selected estimates as bars', () => {
  const svg = context.buildAtlasSvg(options({
    dataset: 'snapshot', snapshotYear: 2, selectedKeys: ['alpha', 'beta'], scale: 'share',
  }));
  const bars = find(svg, element => element.getAttribute('class') === 'snapshot-bar');
  assert.equal(bars.length, 2);
  assert.ok(find(svg, element => element.name === 'text' && /33\.33/.test(element.textContent)).length);
  assert.ok(find(svg, element => element.name === 'text' && /66\.67/.test(element.textContent)).length);
});

test('vertical time retains physical page dimensions and independent label orientation', () => {
  const svg = context.buildAtlasSvg(options({
    widthMm: 610, heightMm: 914, timeOrientation: 'vertical', selectedKeys: ['alpha'],
  }));
  assert.equal(svg.getAttribute('width'), '610mm');
  assert.equal(svg.getAttribute('height'), '914mm');
  const layout = find(svg, element => element.getAttribute('data-time-orientation') === 'vertical')[0];
  assert.equal(layout.getAttribute('transform'), 'translate(610 0) rotate(90)');
  const label = find(svg, element => element.name === 'g' && element.getAttribute('class') === 'atlas-label polity')[0];
  assert.match(label.children[1].getAttribute('transform'), /^rotate\(-90 /);
});

test('vertical poster dates share a right-aligned edge and the plot begins near its heading', () => {
  const svg=context.buildAtlasSvg(options({widthMm:500,heightMm:2000,timeOrientation:'vertical',
    selectedKeys:['alpha'],showLegend:false}));
  const dates=find(svg,element=>element.getAttribute('class')==='date-tick');
  assert.ok(dates.length>2);
  assert.ok(dates.every(date=>date.getAttribute('text-anchor')==='end'));
  const border=find(svg,element=>element.getAttribute('class')==='plot-border')[0];
  const subtitle=find(svg,element=>element.getAttribute('class')==='poster-subtitle')[0];
  assert.ok(border && subtitle);
  assert.ok(Number(border.getAttribute('x'))-Number(subtitle.getAttribute('y'))<=35);
});

test('poster uses the selected years and meaningful measure in the subtitle', () => {
  const territorySvg=context.buildAtlasSvg(options({scale:'share',selectedKeys:['alpha']}));
  const subtitle=find(territorySvg,element=>element.getAttribute('class')==='poster-subtitle')
    .map(element=>element.textContent).join(' ');
  assert.match(subtitle,/WORLD HISTORY/i);
  assert.match(subtitle,/RELATIVE TERRITORY OF STATES, NATIONS, AND EMPIRES/i);
  assert.match(subtitle,/0–4/);
  const populationSvg=context.buildAtlasSvg(options({dataset:'modern',metric:'population',selectedKeys:['USA']}));
  const populationSubtitle=find(populationSvg,element=>element.getAttribute('class')==='poster-subtitle')
    .map(element=>element.textContent).join(' ');
  assert.match(populationSubtitle,/POPULATION/i);
  assert.doesNotMatch(populationSubtitle,/TERRITORY/i);
});

test('regional legend can be hidden and shows every actual regional band color', () => {
  const config=options({palette:'earth',selectedKeys:['alpha','beta'],showLegend:true});
  const svg=context.buildAtlasSvg(config);
  const entries=find(svg,element=>element.getAttribute('class')==='legend-entry');
  assert.equal(entries.length,1);
  const colors=find(svg,element=>element.getAttribute('class')==='area').map(element=>element.getAttribute('fill'));
  const swatches=find(entries[0],element=>element.getAttribute('class')==='legend-swatch').map(element=>element.getAttribute('fill'));
  assert.deepEqual(new Set(swatches),new Set(colors));
  const hidden=context.buildAtlasSvg({...config,showLegend:false});
  assert.equal(find(hidden,element=>element.getAttribute('class')==='legend-entry').length,0);
  const defaultSvg=context.buildAtlasSvg(options({palette:'earth',selectedKeys:['alpha','beta']}));
  assert.equal(find(defaultSvg,element=>element.getAttribute('class')==='legend-entry').length,0);
});

test('regional legend omits colors for bands absent throughout the selected range', () => {
  const config=options({palette:'earth',selectedKeys:['alpha','zero'],showLegend:true});
  const svg=context.buildAtlasSvg(config);
  const areas=find(svg,element=>element.getAttribute('class')==='area');
  const entry=find(svg,element=>element.getAttribute('class')==='legend-entry')[0];
  const swatches=find(entry,element=>element.getAttribute('class')==='legend-swatch');
  assert.equal(swatches.length,1);
  assert.equal(swatches[0].getAttribute('fill'),areas[0].getAttribute('fill'));
});

test('poster and plot have vector borders in either timeline orientation', () => {
  for (const config of [options(), options({widthMm:500,heightMm:2000,timeOrientation:'vertical'})]) {
    const svg=context.buildAtlasSvg(config);
    assert.ok(find(svg,element=>element.getAttribute('class')==='poster-border').length);
    assert.ok(find(svg,element=>element.getAttribute('class')==='plot-border').length);
  }
});

test('population snapshot also has a poster border', () => {
  const svg=context.buildAtlasSvg(options({dataset:'snapshot',snapshotYear:2,selectedKeys:['alpha']}));
  assert.ok(find(svg,element=>element.getAttribute('class')==='poster-border').length);
});

test('poster title defaults to centered and can align with either plot edge', () => {
  const heading = alignment => find(context.buildAtlasSvg(options({titleAlignment: alignment})),
    element => element.name === 'text' && element.getAttribute('class') === 'title')[0];
  assert.equal(heading(undefined).getAttribute('text-anchor'), 'middle');
  assert.equal(heading('left').getAttribute('text-anchor'), 'start');
  assert.equal(heading('right').getAttribute('text-anchor'), 'end');
  const vertical=context.buildAtlasSvg(options({widthMm:610,heightMm:914,timeOrientation:'vertical',
    titleAlignment:'left',selectedKeys:['alpha']}));
  const verticalHeading=find(vertical,element=>element.getAttribute('class')==='title')[0];
  const verticalBorder=find(vertical,element=>element.getAttribute('class')==='plot-border')[0];
  assert.equal(Number(verticalHeading.getAttribute('x')),
    610-Number(verticalBorder.getAttribute('y'))-Number(verticalBorder.getAttribute('height')));
  const snapshot=context.buildAtlasSvg(options({dataset:'snapshot',snapshotYear:2,selectedKeys:['alpha'],titleAlignment:'right'}));
  assert.equal(find(snapshot,element=>element.getAttribute('class')==='title')[0].getAttribute('text-anchor'),'end');
});

test('poster uses a larger decorated Cinzel title in timeline and snapshot exports', () => {
  for (const extra of [{selectedKeys:['alpha']},{dataset:'snapshot',snapshotYear:2,selectedKeys:['alpha']}]) {
    const svg=context.buildAtlasSvg(options(extra));
    const style=find(svg,element=>element.name==='style')[0].textContent;
    const heading=find(svg,element=>element.getAttribute('class')==='title')[0];
    assert.match(style,/\.title\{[^}]*Cinzel/);
    assert.ok(Number(heading.getAttribute('font-size'))>22);
    assert.ok(Number(heading.getAttribute('font-size'))<=24);
    assert.equal(find(svg,element=>element.getAttribute('class')==='title-rule').length,2);
  }
});

test('narrow modern country bands can use readable vertical labels', () => {
  const previous=context.countryAreas.USA;
  context.countryAreas.USA=['United States',[1,1,1,1,1]];
  context.countryAreas.TEST=['Testland',[0.012,0.012,0.012,0.012,0.012]];
  context.regions.TEST='America';
  try {
    const svg=context.buildAtlasSvg(options({dataset:'modern',selectedKeys:['USA','TEST'],
      widthMm:500,heightMm:2000,timeOrientation:'vertical',textOrientation:'mixed',scale:'share'}));
    const label=find(svg,element=>element.getAttribute('class')==='atlas-label polity' &&
      element.getAttribute('data-label')==='Testland')[0];
    assert.ok(label,'a narrow country band should receive a label');
    const text=find(label,element=>element.name==='text')[0];
    assert.ok(Number(text.getAttribute('font-size'))>=2.4 && Number(text.getAttribute('font-size'))<4.8);
    assert.equal(text.getAttribute('transform'),null,'the rotated timeline makes this text vertical on the poster');
  } finally { context.countryAreas.USA=previous; delete context.countryAreas.TEST; delete context.regions.TEST; }
});

test('vertical poster leaves breathing room after the timeline', () => {
  const svg=context.buildAtlasSvg(options({widthMm:500,heightMm:2000,timeOrientation:'vertical',showLegend:false}));
  const border=find(svg,element=>element.getAttribute('class')==='plot-border')[0];
  assert.ok(Number(border.getAttribute('x'))+Number(border.getAttribute('width'))<=1972);
});

test('SVG reports placed and unplaced labels separately', () => {
  context.atlas.events=[{id:'global',layer:'other',label:'Global event',startYear:1,endYear:2,
    regionGroup:'global',sourceSections:[],sourceCells:[]}];
  try {
    const svg=context.buildAtlasSvg(options({selectedKeys:['alpha'],eventLayers:{
      regional:false,warsAndBattles:false,other:true,
    }}));
    assert.ok(svg.getAttribute('data-placed-labels'), 'placed-label metadata is available');
    assert.ok(JSON.parse(svg.getAttribute('data-placed-labels')).includes('Alpha'));
    assert.match(svg.getAttribute('data-crowded-labels'),/Global event/);
  } finally { context.atlas.events=[]; }
});

test('jumping to a period computes a zoomed viewport within the full timeline', () => {
  for (const axis of ['linear','log']) {
    const mapper=context.createTimeMapper(-3400,2024,axis,50,2024);
    const view=context.periodViewport(mapper,1900,1950);
    assert.ok(view.zoom>1);
    assert.ok(Math.abs(mapper.yearAt(view.offset)-1900)<1e-7);
    assert.ok(Math.abs(mapper.yearAt(view.offset+1/view.zoom)-1950)<1e-7);
  }
});

test('print dialog defaults to the full available dataset range even when zoomed', () => {
  const start=source.indexOf("byId('openPrint').onclick=()=>{");
  const end=source.indexOf("byId('closePrint').onclick=",start);
  const elements=new Map();
  const byId=id=>{
    if (!elements.has(id)) elements.set(id,{showModal() {},querySelector:()=>({}),
      get valueAsNumber() { return Number(this.value); }});
    return elements.get(id);
  };
  const env={byId, snapshot:()=>false, data:()=>({alpha:['Alpha',[1]]}), hiddenKeys:()=>[],
    state:{zoom:4,start:1900,end:1950,cliopatria:false,combined:false,modern:false,
      people:false,year:1700,aliases:{},names:true,focus:50,smallThreshold:7},
    first:-3400,last:2024,step:2,left:0,right:1,
    measure:()=>{},timeAt:x=>1900+x*50,refreshAtlasPreview:()=>{}};
  vm.runInNewContext(source.slice(start,end),env);
  vm.runInNewContext(source.slice(source.indexOf('function atlasOptionsFromControls()'),
    source.indexOf('function atlasOptionsError(')),env);
  byId('openPrint').onclick();
  assert.equal(byId('atlasStart').value,-3400);
  assert.equal(byId('atlasEnd').value,2024);
  assert.equal(byId('atlasGrouping').value,'small');
  assert.equal(byId('atlasSmallThreshold').value,2);
  assert.equal(byId('atlasSmallThresholdControl').hidden,false);
  assert.equal(byId('atlasTextOrientation').value,'horizontal');
  assert.equal(byId('atlasAxis').value,'linear');
  assert.equal(byId('atlasEventsRegional').checked,false);
  assert.equal(byId('atlasEventsWars').checked,false);
  assert.equal(byId('atlasEventsOther').checked,false);
  assert.equal(byId('atlasShowGrid').checked,true);
  assert.equal(byId('atlasSmooth').value,15);
  assert.equal(byId('atlasSmoothValue').textContent,'15 yr');
  assert.equal(env.atlasOptionsFromControls().smoothRadius,3.25);
  env.state.modern=true;
  env.first=1960;
  env.step=1;
  byId('openPrint').onclick();
  assert.equal(byId('atlasStart').value,1960);
  assert.equal(byId('atlasEnd').value,2024);
  assert.equal(env.atlasOptionsFromControls().smoothRadius,7);
});

test('15-year smoothing weights partial two-year samples and handles data boundaries', () => {
  const result=context.movingAverage([1,0,0,0,0,0,0,0,0],3.25);
  assert.ok(Math.abs(result[4]-1/30)<1e-12);
  assert.ok(Math.abs(result[0]-4/17)<1e-12);
  assert.equal(result[8],0);
  assert.doesNotThrow(()=>context.buildAtlasSvg(options({smoothRadius:3.25})));
});

test('print starts at the first selected unsmoothed civilization in preview and download', () => {
  const years=context.historyYears, last=context.last, alpha=context.territory.alpha[1], beta=context.territory.beta[1];
  context.historyYears=[0,2,4,6,8,10];
  context.last=10;
  context.territory.alpha[1]=[0,0,1,1,1,1];
  context.territory.beta[1]=[1,1,1,1,1,1];
  try {
    for (const smoothRadius of [0,2]) for (const preview of [true,false]) {
      const config=options({endYear:10,selectedKeys:['alpha'],smoothRadius,preview,timeOrientation:'vertical',
        widthMm:500,heightMm:2000,showGrid:true});
      const svg=context.buildAtlasSvg(config);
      assert.equal(find(svg,e=>e.getAttribute('id')==='atlasSvgTitle')[0].textContent,
        'Atlas of civilizations, 4 to 10');
      assert.equal(find(svg,e=>e.getAttribute('class')==='date-tick')[0].textContent,'4');
      const border=find(svg,e=>e.getAttribute('class')==='plot-border')[0];
      assert.equal(Number(/^M([-\d.]+),/.exec(firstPath(svg))[1]),Number(border.getAttribute('x')));
    }
    context.downloadAtlasSvg(options({endYear:10,selectedKeys:['alpha'],smoothRadius:2}));
    assert.match(downloaded,/^atlas-4-10-/);
  } finally {
    context.historyYears=years; context.last=last;
    context.territory.alpha[1]=alpha; context.territory.beta[1]=beta;
  }
});

test('print preserves the chosen start when a civilization is already present', () => {
  const years=context.historyYears, last=context.last, alpha=context.territory.alpha[1];
  context.historyYears=[0,2,4,6,8];
  context.last=8;
  context.territory.alpha[1]=[0,0,1,1,1];
  try {
    const svg=context.buildAtlasSvg(options({startYear:5,endYear:8,selectedKeys:['alpha'],smoothRadius:1}));
    assert.equal(find(svg,e=>e.getAttribute('id')==='atlasSvgTitle')[0].textContent,
      'Atlas of civilizations, 5 to 8');
  } finally { context.historyYears=years; context.last=last; context.territory.alpha[1]=alpha; }
});

test('Cliopatria print trims using the selected raw series across time scales', () => {
  const raw=context.cliopatriaData['clio:Alpha'], individual=context.cliopatriaIndividualData['clio:Alpha'];
  context.cliopatriaData['clio:Alpha']=['Alpha',[0,0,1,1,1]];
  context.cliopatriaIndividualData['clio:Alpha']=context.cliopatriaData['clio:Alpha'];
  try {
    for (const axis of ['linear','log','events']) {
      const svg=context.buildAtlasSvg(options({dataset:'cliopatria',selectedKeys:['clio:Alpha'],
        axis,smoothRadius:1,grouping:'individual'}));
      assert.equal(svg.getAttribute('data-start-year'),'2');
    }
  } finally { context.cliopatriaData['clio:Alpha']=raw; context.cliopatriaIndividualData['clio:Alpha']=individual; }
});

test('print retains a valid interval when the first civilization starts at the end', () => {
  const raw=context.cliopatriaData['clio:Alpha'], individual=context.cliopatriaIndividualData['clio:Alpha'];
  context.cliopatriaData['clio:Alpha']=['Alpha',[0,0,0,0,1]];
  context.cliopatriaIndividualData['clio:Alpha']=context.cliopatriaData['clio:Alpha'];
  try {
    const svg=context.buildAtlasSvg(options({dataset:'cliopatria',selectedKeys:['clio:Alpha']}));
    assert.equal(svg.getAttribute('data-start-year'),'3');
  } finally { context.cliopatriaData['clio:Alpha']=raw; context.cliopatriaIndividualData['clio:Alpha']=individual; }
});

test('curves pass through sampled endpoints with continuous nonzero slopes', () => {
  const path = context.atlasBoundary([0, 1, 2], [0, 1, 2]);
  assert.match(path, /^M0,0C0\.333,0\.333 0\.667,0\.667 1,1C/);
  assert.match(path, /2,2$/);
});

test('print moving average is independent of corner rounding', () => {
  const previous = context.territory.alpha[1];
  context.territory.alpha[1] = [0, 6, 0];
  try {
    const raw = context.buildAtlasSvg(options({selectedKeys: ['alpha', 'beta'], smoothRadius: 0, cornerRounding: 0}));
    const average = context.buildAtlasSvg(options({selectedKeys: ['alpha', 'beta'], smoothRadius: 1, cornerRounding: 0}));
    const rounded = context.buildAtlasSvg(options({selectedKeys: ['alpha', 'beta'], smoothRadius: 1, cornerRounding: 100}));
    assert.equal(firstY(firstPath(raw)), 462);
    assert.ok(firstY(firstPath(average)) < 462);
    assert.equal(firstY(firstPath(rounded)), firstY(firstPath(average)));
    assert.doesNotMatch(firstPath(average), /C/);
    assert.match(firstPath(rounded), /C/);
  } finally {
    context.territory.alpha[1] = previous;
  }
});

test('print moving averages use samples outside the selected range', () => {
  const previous = context.territory.alpha[1];
  context.territory.alpha[1] = [0, 6, 0];
  try {
    const svg = context.buildAtlasSvg(options({
      startYear: 2, endYear: 4, selectedKeys: ['alpha', 'beta'], smoothRadius: 1, cornerRounding: 0,
    }));
    assert.equal(firstY(firstPath(svg)), 330.667);
  } finally {
    context.territory.alpha[1] = previous;
  }
});

test('Cliopatria uses curved paths when corner rounding is enabled', () => {
  const svg = context.buildAtlasSvg(options({dataset: 'cliopatria', selectedKeys: ['clio:Alpha']}));
  assert.match(firstPath(svg), /C/);
  assert.doesNotMatch(firstPath(svg), /H[\d.]+V[\d.]+/);
});

test('rounded stacked boundaries cannot cross between samples', () => {
  const positions = [0, 1, 2];
  const boundaries = [[10, 10, 10], [9, 8, 2], [8, 7.99, 1.99]];
  const slopes = context.atlasSafeSlopes(positions, boundaries);
  for (let band = 1; band < boundaries.length; band++) {
    for (let i = 0; i < positions.length - 1; i++) {
      const gapStart = boundaries[band - 1][i] - boundaries[band][i];
      const gapEnd = boundaries[band - 1][i + 1] - boundaries[band][i + 1];
      const slopeStart = slopes[band - 1][i] - slopes[band][i];
      const slopeEnd = slopes[band - 1][i + 1] - slopes[band][i + 1];
      assert.ok(gapStart + slopeStart / 3 >= -1e-10);
      assert.ok(gapEnd - slopeEnd / 3 >= -1e-10);
    }
  }
});

test('local corner rounding visibly softens peaks without crossing neighboring bands', () => {
  const positions = Array.from({length: 41}, (_, index) => index);
  const lower = positions.map(() => 30);
  const upper = positions.map(x => 20 - Math.abs(x - 20));
  const raw = context.roundAtlasBoundaries(positions, [lower, upper], 0);
  const rounded = context.roundAtlasBoundaries(positions, [lower, upper], 100);
  assert.equal(raw[1][20], 20);
  assert.ok(rounded[1][20] <= 15);
  assert.ok(rounded[1][20] > rounded[1][10]);
  for (let index = 0; index < positions.length; index++)
    assert.ok(rounded[0][index] >= rounded[1][index]);
});

test('label candidates are limited to the requested interval and ordered by distance', () => {
  const indexes = Array.from(context.atlasCandidateIndexes(
    [0, 1, 2, 3, 4], [0, 10, 20, 30, 40], 1, 3, 22, 0, 40, 2, 15,
  ));
  assert.deepEqual(indexes, [2, 3, 1]);
});

test('unsupported global events are reported without a global lane', () => {
  context.atlas.events = [{
    id: 'global', layer: 'other', label: 'Global event', startYear: 1, endYear: 2,
    regionGroup: 'global', sourceSections: ['Sheet'], sourceCells: ['A1'],
  }];
  const svg = context.buildAtlasSvg(options({selectedKeys: ['alpha'], eventLayers: {
    regional: false, warsAndBattles: false, other: true,
  }}));
  assert.equal(find(svg, element => element.textContent === 'Global / unspecified').length, 0);
  assert.match(svg.getAttribute('data-crowded-labels'), /Global event.*unsupported region/);
  context.atlas.events = [];
});

test('Cliopatria events can be placed in mapped regions', () => {
  const previous = context.cliopatriaGroups['clio:Alpha'];
  context.cliopatriaGroups['clio:Alpha'] = 'Region';
  context.atlas.events.push({id:'mapped', layer:'regional', label:'Event', startYear:0, endYear:2,
    regionGroup:'Region', sourceSections:[], sourceCells:[]});
  try {
    const svg = context.buildAtlasSvg(options({dataset:'cliopatria', selectedKeys:['clio:Alpha'],
      eventLayers:{regional:true, warsAndBattles:false, other:false}}));
    assert.ok(find(svg, element => element.getAttribute('class') === 'atlas-label event').length,
      svg.getAttribute('data-crowded-labels'));
  } finally {
    context.cliopatriaGroups['clio:Alpha'] = previous;
    context.atlas.events.pop();
  }
});

test('combined history print allows events in mapped regions', () => {
  context.atlas.events.push({id:'mapped-combined', layer:'regional', label:'Event', startYear:0, endYear:4,
    regionGroup:'Region', sourceSections:[], sourceCells:[]});
  try {
    const svg=context.buildAtlasSvg(options({dataset:'combined',selectedKeys:['alpha'],
      eventLayers:{regional:true,warsAndBattles:false,other:false}}));
    assert.ok(find(svg, element=>element.getAttribute('class')==='atlas-label event').length);
  } finally { context.atlas.events.pop(); }
});

test('crowded labels do not prevent SVG download', () => {
  downloaded = undefined;
  context.atlas.events = [{
    id: 'global', layer: 'other', label: 'Global event', startYear: 1, endYear: 2,
    regionGroup: 'Unknown', sourceSections: ['Sheet'], sourceCells: ['A1'],
  }];
  context.downloadAtlasSvg(options({selectedKeys: ['zero'], eventLayers: {
    regional: false, warsAndBattles: false, other: true,
  }}));
  assert.match(downloaded, /\.svg$/);
  context.atlas.events = [];
});

test('print logarithmic time expands recent years without changing endpoints', () => {
  const linear = firstPath(context.buildAtlasSvg(options({selectedKeys: ['alpha']})));
  const logarithmic = firstPath(context.buildAtlasSvg(options({
    selectedKeys: ['alpha'], axis: 'log', focusOffset: 1,
  })));
  const firstCurveEnd = path => Number(/C[^ ]+ [^ ]+ ([-\d.]+),/.exec(path)[1]);
  assert.ok(firstCurveEnd(logarithmic) < firstCurveEnd(linear));
});

test('mixed text direction places labels and event text in matching regions', () => {
  context.atlas.events = [{
    id: 'regional', layer: 'regional', label: 'Event', startYear: 1, endYear: 2,
    regionGroup: 'Region', sourceSections: ['Sheet'], sourceCells: ['A1'],
  }];
  const svg = context.buildAtlasSvg(options({
    selectedKeys: ['alpha'], textOrientation: 'mixed',
    eventLayers: {regional: true, warsAndBattles: false, other: false},
  }));
  assert.ok(find(svg, element => element.getAttribute('class') === 'atlas-label event').length);
  context.atlas.events = [];
});

test('enabled events take priority over a competing polity label', () => {
  context.atlas.events = [{
    id: 'regional', layer: 'regional', label: 'Long historical event', startYear: 2, endYear: 2,
    regionGroup: 'Region', sourceSections: ['Sheet'], sourceCells: ['A1'],
  }];
  const svg = context.buildAtlasSvg(options({
    selectedKeys: ['alpha'], eventLayers: {regional: true, warsAndBattles: false, other: false},
  }));
  assert.equal(find(svg, element => element.getAttribute('class') === 'atlas-label event').length, 1);
  context.atlas.events = [];
});

test('a battle fits in a narrow band using smaller readable text', () => {
  const previous = context.territory.beta[1], previousGroup = context.historyGroups.beta;
  context.territory.beta[1] = [50, 50, 50];
  context.historyGroups.beta = 'Other';
  context.atlas.events.push({id:'battle',layer:'wars_and_battles',label:'Battle',startYear:2,endYear:2,
    regionGroup:'Region',sourceSections:[],sourceCells:[]});
  try {
    const svg=context.buildAtlasSvg(options({selectedKeys:['alpha','beta'], cornerRounding:0, names:false,
      eventLayers:{regional:false,warsAndBattles:true,other:false}}));
    const label=find(svg,element=>element.getAttribute('class')==='atlas-label event')[0];
    assert.ok(label, 'battle should fit');
    assert.ok(Number(label.children[1].getAttribute('font-size')) < 3.2);
  } finally {
    context.territory.beta[1] = previous;
    context.historyGroups.beta = previousGroup;
    context.atlas.events.pop();
  }
});

test('an event is omitted if it only fits below half the date font size', () => {
  const previous=context.territory.beta, group=context.historyGroups.beta;
  context.territory.beta=['Beta',[54,54,54]];
  context.historyGroups.beta='Other';
  context.atlas.events.push({id:'battle',layer:'wars_and_battles',label:'Battle',startYear:2,endYear:2,
    regionGroup:'Region',sourceSections:[],sourceCells:[]});
  try {
    const svg=context.buildAtlasSvg(options({selectedKeys:['alpha','beta'],cornerRounding:0,names:false,
      eventLayers:{regional:false,warsAndBattles:true,other:false}}));
    assert.equal(find(svg,element=>element.getAttribute('class')==='atlas-label event').length,0);
    assert.match(svg.getAttribute('data-crowded-labels'),/Battle/);
  } finally { context.territory.beta=previous; context.historyGroups.beta=group; context.atlas.events.pop(); }
});

test('print atlas does not include the states worldwide graph', () => {
  const svg = context.buildAtlasSvg(options({selectedKeys: ['alpha'], stateGraph: true}));
  assert.equal(find(svg, element => element.getAttribute('class') === 'state-graph').length, 0);
});

test('custom palette controls bands, paper and text colors', () => {
  const svg = context.buildAtlasSvg(options({
    selectedKeys: ['alpha'], palette: 'custom',
    customPalette: {anchors: ['#123456', '#234567', '#345678', '#456789', '#56789a'],
      background: '#eeeecc', ink: '#112233'},
  }));
  const area = find(svg, element => element.getAttribute('class') === 'area')[0];
  assert.equal(area.getAttribute('fill'), '#123456');
  assert.ok(find(svg, element => element.name === 'rect' && element.getAttribute('fill') === '#eeeecc').length);
  assert.match(find(svg, element => element.name === 'style')[0].textContent, /text\{fill:#112233/);
});

test('earth colors differ for bands that touch when intervening series are absent', () => {
  const previous = {territory: context.territory, groups: context.historyGroups};
  context.territory = {};
  context.historyGroups = {};
  const keys = ['a', 'b', 'c', 'd', 'e', 'f'];
  keys.forEach((key, index) => {
    context.territory[key] = [key, index === 0 || index === 5 ? [1, 1, 1] : [0, 0, 1]];
    context.historyGroups[key] = `region${index}`;
  });
  try {
    const svg = context.buildAtlasSvg(options({palette:'earth', selectedKeys:keys, cornerRounding:0}));
    const areas = find(svg, element => element.getAttribute('class') === 'area');
    assert.notEqual(areas[0].getAttribute('fill'), areas[5].getAttribute('fill'));
  } finally {
    context.territory = previous.territory;
    context.historyGroups = previous.groups;
  }
});

test('earth colors use additional shades when five anchors cannot color all touching bands', () => {
  const previous = {years:context.historyYears, territory:context.territory, groups:context.historyGroups,
    last:context.last};
  const keys=['a','b','c','d','e','f'], pairs=[];
  keys.forEach((one,index)=>keys.slice(index+1).forEach(two=>pairs.push([one,two])));
  context.historyYears=pairs.map((_,index)=>index);
  context.last=pairs.length-1;
  context.territory={};
  context.historyGroups={};
  for (const key of keys) {
    context.territory[key]=[key,pairs.map(pair=>pair.includes(key) ? 1 : 0)];
    context.historyGroups[key]='Region';
  }
  try {
    const svg=context.buildAtlasSvg(options({startYear:0,endYear:14,palette:'earth',selectedKeys:keys,cornerRounding:0,names:false}));
    const areas=find(svg,element=>element.getAttribute('class')==='area');
    assert.equal(new Set(areas.map(area=>area.getAttribute('fill'))).size,6);
  } finally {
    context.historyYears=previous.years;
    context.territory=previous.territory;
    context.historyGroups=previous.groups;
    context.last=previous.last;
  }
});

test('chart and SVG palettes produce matching Earth colors for the same selected bands', () => {
  const keys=['alpha','beta'];
  const expected=context.chartPaletteColors(keys,[[1,1,1],[3,3,3]],context.historyGroups,
    {anchors:['#a84f38','#687c4e','#b78e58','#647575','#b77f70']},true);
  const svg=context.buildAtlasSvg(options({palette:'earth',selectedKeys:keys,cornerRounding:0}));
  const areas=find(svg,element=>element.getAttribute('class')==='area');
  assert.equal(areas[0].getAttribute('fill'),expected.alpha);
  assert.equal(areas[1].getAttribute('fill'),expected.beta);
});

test('event-focused scale expands both busy events and territorial changes and remains invertible', () => {
  const years=Array.from({length:101},(_,index)=>index);
  const source={a:['A',years.map(year=>year>=75 ? 20 : 1)]};
  const mapper=context.createEventTimeMapper(0,100,[{startYear:24,endYear:26}],years,source,['a']);
  const span=(a,b)=>mapper.fraction(b)-mapper.fraction(a);
  assert.ok(span(20,30)>span(40,50), 'event-dense period is expanded');
  assert.ok(span(70,80)>span(40,50), 'territorial transition is expanded');
  for (const year of [0,12.5,25,50,75,100])
    assert.ok(Math.abs(mapper.yearAt(mapper.fraction(year))-year)<1e-8);
  const quiet=context.createEventTimeMapper(0,100,[],years,{a:['A',years.map(()=>1)]},['a']);
  assert.equal(quiet.fraction(25),.25);
});

test('SVG event-focused spacing changes when the event layer is enabled', () => {
  const previous = {years:context.historyYears, values:context.territory.alpha[1], last:context.last};
  context.historyYears=Array.from({length:101},(_,index)=>index);
  context.territory.alpha[1]=Array(101).fill(1);
  context.last=100;
  context.atlas.events.push({id:'battle',layer:'wars_and_battles',label:'Battle',startYear:24,endYear:26,
    regionGroup:'Region',sourceSections:[],sourceCells:[]});
  try {
    const config=options({startYear:0,endYear:100,axis:'events',selectedKeys:['alpha'],cornerRounding:0,names:false});
    const quiet=context.buildAtlasSvg({...config,preview:true});
    const busy=context.buildAtlasSvg({...config,preview:true,eventLayers:{regional:false,warsAndBattles:true,other:false}});
    assert.notEqual(firstPath(quiet),firstPath(busy));
  } finally {
    context.historyYears=previous.years;
    context.territory.alpha[1]=previous.values;
    context.last=previous.last;
    context.atlas.events.pop();
  }
});

test('SVG defaults to linear time spacing', () => {
  const config=options({dataset:'modern',selectedKeys:['USA'],names:false});
  delete config.axis;
  assert.equal(firstPath(context.buildAtlasSvg(config)),
    firstPath(context.buildAtlasSvg({...config,axis:'linear'})));
});

test('print dimensions allow larger pages', () => {
  assert.doesNotThrow(() => context.buildAtlasSvg(options({widthMm: 5000, heightMm: 2500, selectedKeys: ['alpha']})));
});

test('approximate preview reduces plotted samples and omits expensive labels', () => {
  const previous = {years: context.historyYears, values: context.territory.alpha[1], last: context.last};
  context.historyYears = Array.from({length: 1001}, (_, index) => index);
  context.territory.alpha[1] = Array.from({length: 1001}, () => 1);
  context.last = 1000;
  try {
    const config = options({startYear: 0, endYear: 1000, selectedKeys: ['alpha'], cornerRounding: 0});
    const preview = context.buildAtlasSvg({...config, preview: true});
    const full = context.buildAtlasSvg(config);
    assert.equal(preview.getAttribute('data-preview'), 'true');
    assert.ok(firstPath(preview).length < firstPath(full).length / 2);
    assert.equal(find(preview, element => element.getAttribute('class') === 'atlas-label polity').length, 0);
    assert.equal(find(full, element => element.getAttribute('class') === 'atlas-label polity').length, 1);
  } finally {
    context.historyYears = previous.years;
    context.territory.alpha[1] = previous.values;
    context.last = previous.last;
  }
});

test('large selections use a lower preview geometry budget without reducing the download', () => {
  const previous = {years: context.historyYears, territory: context.territory, groups: context.historyGroups,
    colors: context.colors, last: context.last};
  context.historyYears = Array.from({length: 1001}, (_, index) => index);
  context.territory = {};
  context.historyGroups = {};
  context.colors = {};
  const selectedKeys = Array.from({length: 300}, (_, index) => `series${index}`);
  for (const key of selectedKeys) {
    context.territory[key] = [key, Array(1001).fill(1)];
    context.historyGroups[key] = 'Region';
    context.colors[key] = '#111111';
  }
  context.last = 1000;
  try {
    const config = options({startYear: 0, endYear: 1000, selectedKeys, cornerRounding: 0, names: false});
    const preview = context.buildAtlasSvg({...config, preview: true});
    const full = context.buildAtlasSvg(config);
    const previewPoints = [...firstPath(preview).matchAll(/[ML]/g)].length;
    const fullPoints = [...firstPath(full).matchAll(/[ML]/g)].length;
    assert.ok(previewPoints <= 210, `preview uses ${previewPoints} boundary points`);
    assert.ok(fullPoints > 1900, `download uses ${fullPoints} boundary points`);
  } finally {
    context.historyYears = previous.years;
    context.territory = previous.territory;
    context.historyGroups = previous.groups;
    context.colors = previous.colors;
    context.last = previous.last;
  }
});

test('repeated previews reuse smoothed source data', () => {
  const previous = context.territory.alpha[1];
  let reads = 0;
  context.territory.alpha[1] = new Proxy(previous, {
    get(target, property, receiver) {
      if (typeof property === 'string' && /^\d+$/.test(property)) reads++;
      return Reflect.get(target, property, receiver);
    },
  });
  try {
    const config = options({selectedKeys: ['alpha'], smoothRadius: 2, preview: true});
    context.buildAtlasSvg(config);
    const firstReads = reads;
    reads = 0;
    context.buildAtlasSvg({...config, widthMm: 1000});
    assert.ok(reads < firstReads, `second preview read ${reads} samples, first read ${firstReads}`);
  } finally {
    context.territory.alpha[1] = previous;
  }
});

test('resizing a small-band preview reuses its full-range classification', () => {
  const previous=context.territory.alpha[1];
  let reads=0;
  context.territory.alpha[1]=new Proxy(previous,{
    get(target,property,receiver) {
      if (typeof property==='string' && /^\d+$/.test(property)) reads++;
      return Reflect.get(target,property,receiver);
    },
  });
  try {
    const config=options({selectedKeys:['alpha','beta'],grouping:'small',smallThreshold:2,preview:true});
    context.buildAtlasSvg(config);
    const firstReads=reads;
    reads=0;
    context.buildAtlasSvg({...config,widthMm:1000});
    assert.ok(reads<firstReads, `second preview read ${reads} samples, first read ${firstReads}`);
  } finally { context.territory.alpha[1]=previous; }
});

test('changing the small-band threshold reuses measured widths', () => {
  const previous=context.territory.alpha[1];
  let reads=0;
  context.territory.alpha[1]=new Proxy(previous,{
    get(target,property,receiver) {
      if (typeof property==='string' && /^\d+$/.test(property)) reads++;
      return Reflect.get(target,property,receiver);
    },
  });
  try {
    const config=options({selectedKeys:['alpha','beta'],grouping:'small',smallThreshold:2,preview:true});
    context.buildAtlasSvg(config);
    const firstReads=reads;
    reads=0;
    context.buildAtlasSvg({...config,smallThreshold:3});
    assert.ok(reads<firstReads, `threshold change read ${reads} samples, first read ${firstReads}`);
  } finally { context.territory.alpha[1]=previous; }
});

test('longer poster time axes show more than forty dated ticks in a serif face', () => {
  const previous = {years: context.historyYears, values: context.territory.alpha[1], last: context.last};
  context.historyYears = [0, 250, 500, 750, 1000];
  context.territory.alpha[1] = [1, 1, 1, 1, 1];
  context.last = 1000;
  try {
    const short = context.buildAtlasSvg(options({startYear: 0, endYear: 1000, widthMm: 2000, selectedKeys: ['alpha']}));
    const long = context.buildAtlasSvg(options({startYear: 0, endYear: 1000, widthMm: 5000, selectedKeys: ['alpha']}));
    const vertical = context.buildAtlasSvg(options({
      startYear: 0, endYear: 1000, widthMm: 610, heightMm: 5000,
      timeOrientation: 'vertical', selectedKeys: ['alpha'],
    }));
    const dates = svg => find(svg, element => element.getAttribute('class') === 'date-tick');
    assert.ok(dates(long).length > 40);
    assert.ok(dates(long).length > dates(short).length);
    assert.ok(dates(vertical).length > 40);
    assert.match(find(long, element => element.name === 'style')[0].textContent, /\.date-tick\{[^}]*Bodoni Moda/);
  } finally {
    context.historyYears = previous.years;
    context.territory.alpha[1] = previous.values;
    context.last = previous.last;
  }
});
