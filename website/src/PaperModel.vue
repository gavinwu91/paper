<script setup>
// Geometry in a 100 × 100 sheet. Each footprint leaves the central avenues clear.
const blocks = [
  [7, 9, 16, 24, 23], [28, 8, 14, 24, 34], [60, 10, 13, 17, 46],
  [77, 10, 15, 24, 28], [9, 60, 12, 24, 13], [27, 62, 14, 23, 19],
  [61, 61, 28, 12, 14], [61, 78, 23, 12, 8],
]
const trees = [[13,39],[22,39],[31,39],[41,39],[64,35],[72,35],[86,40],[9,55],[34,55],[71,55],[81,55],[91,55],[90,84],[23,87]]
</script>

<template>
  <div class="model" aria-hidden="true">
    <div class="sheet">
      <div class="avenue"></div><div class="avenue cross"></div>
      <div v-for="([x,y,w,d,h], i) in blocks" :key="i" class="block"
           :style="{left:x+'%',top:y+'%',width:w+'%',height:d+'%', '--height':h+'cqw','--delay':(i*65)+'ms'}">
        <div class="wall front"></div><div class="wall side"></div>
        <div class="roof"><i></i></div>
      </div>
      <div v-for="([x,y], i) in trees" :key="'tree'+i" class="tree" :style="{left:x+'%',top:y+'%'}"></div>
    </div>
  </div>
</template>

<style scoped>
.model {
  position:absolute; width:min(38vw, 60svh); aspect-ratio:1; top:55%; left:70%;
  translate:-50% -50%; container-type:inline-size; perspective:1500px; pointer-events:none;
}
.sheet, .block { transform-style:preserve-3d; position:absolute; }
.sheet {
  inset:0; background:linear-gradient(110deg,#fff,#e4efff); border-radius:1%;
  box-shadow:0 4px #b3d2fa,0 8px white,0 12px #98b9ed,0 17px white,0 30px 60px #002e8955;
  transform:rotateX(55deg) rotateZ(-33deg);
}
.avenue { position:absolute; inset:45% 0; background:#bedbff; border-block:1px solid #91bfff; }
.avenue::after { content:''; position:absolute; inset:50% 0 auto; border-top:2px dashed white; }
.cross { transform:rotate(90deg); }
.block {
  background:#c5daef; box-shadow:-2cqw -2cqw 3cqw #456caf38;
  transform:scaleZ(1);
}
.wall, .roof { position:absolute; background:white; }
.wall {
  height:var(--height); width:100%; bottom:0; transform-origin:bottom;
  transform:rotateX(-90deg); padding:1.4cqw;
  background:linear-gradient(105deg,#f7fcff,#cee3ff);
}
.wall::after {
  content:''; display:block; height:100%;
  background:repeating-linear-gradient(90deg,transparent 0 1.45cqw,#e7f3ff 1.45cqw 2.35cqw),
             repeating-linear-gradient(#8db8e9 0 1.9cqw,transparent 1.9cqw 3cqw);
}
.side { inset:0 auto auto 0; height:100%; width:var(--height); transform-origin:left; transform:rotateY(-90deg); background:#89afe5; }
.side::after { background:repeating-linear-gradient(90deg,#628fcb 0 1.85cqw,transparent 1.85cqw 3cqw); }
.roof { inset:0; transform:translateZ(var(--height)); padding:1.2cqw; }
.roof i { display:block; height:100%; background:linear-gradient(35deg,#edf6ff,#dceafa); box-shadow:inset .45cqw .45cqw .4cqw #a8bfde; }
.tree {
  position:absolute; width:4cqw; height:9cqw; transform-origin:bottom; margin-top:-9cqw;
  background:linear-gradient(90deg,#2f83d2 50%,#87cfff 50%); clip-path:polygon(50% 0,100% 100%,0 100%);
  transform:rotateZ(33deg) rotateX(-90deg);
}
@media(max-width:800px) {
  .model { width:min(62vw,34svh); left:50%; top:71%; }
}
@media(prefers-reduced-motion:no-preference) {
  .block { animation: build 950ms var(--delay) cubic-bezier(.22,.8,.22,1) backwards; }
  @keyframes build { from { transform:scaleZ(.015); } }
  .sheet {
    transform:rotateX(calc(55deg - var(--open,0) * 15deg + (var(--pointer-y,.5) - .5) * 8deg))
              rotateZ(calc(-33deg + var(--open,0) * 20deg + (var(--pointer-x,.5) - .5) * 12deg));
    transition: transform 320ms ease-out;
  }
  .model { scale:calc(1 + var(--open,0) * .4); }
}
</style>
