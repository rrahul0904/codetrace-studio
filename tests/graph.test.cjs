const test=require('node:test'),assert=require('node:assert/strict'),g=require('../public/graph.js');
const a={frames:[{id:'f1'}],heap:{o1:{}},cells:{},references:[{source:'f1',target:'o1'}]};
const b={frames:[{id:'f1'},{id:'f2'}],heap:{o2:{}},cells:{c1:{}},references:[{source:'f1',target:'o2'},{source:'o2',target:'c1'},{source:'o2',target:'o9'}]};
test('stable object slots and frame positions across snapshots',()=>{const slots=g.slots([a,b]);const x=g.layout(a,slots),y=g.layout(b,slots);assert.equal(x.nodes[0].y,y.nodes[0].y);assert.equal(y.nodes.find(n=>n.id==='o2').y,128);assert.equal(g.layout({...a,heap:{o2:{}}},slots).nodes.find(n=>n.id==='o2').y,128);});
test('edges only target present nodes',()=>{assert.equal(g.layout(b,g.slots([a,b])).edges.length,2);});

test('reference anchors distinguish individual frame variable rows',()=>{const s={frames:[{id:'f1',vars:{a:{ref:'o1'},b:{ref:'o1'}}}],heap:{o1:{type:'list',items:['1']}},cells:{},references:[{source:'f1',target:'o1',label:'a'},{source:'f1',target:'o1',label:'b'}]};const m=g.detailedLayout(s,g.slots([s]));assert.equal(m.edges.length,2);assert.notEqual(m.edges[0].anchorY,m.edges[1].anchorY);});
