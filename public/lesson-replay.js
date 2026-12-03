/* Mount an actual local execution visualizer only when a learner opens a lesson. */
'use strict';
for(const article of document.querySelectorAll('article[data-example]')){
 const run=article.querySelector('a.action[href^="/visualize.html#"]');
 if(!run)continue;
 const url=new URL(run.getAttribute('href'),location.origin);
 const params=new URLSearchParams(url.hash.slice(1));
 if(!['311','js'].includes(params.get('py'))||!params.get('code'))continue;
 const details=document.createElement('details');details.className='lesson-replay';
 const summary=document.createElement('summary');summary.textContent='Step through this example here';details.append(summary);
 const hint=document.createElement('p');hint.className='muted';hint.textContent='Run the example and use the timeline to inspect intermediate values, then open the full editor to experiment.';details.append(hint);
 details.addEventListener('toggle',()=>{
  if(!details.open){details.querySelector('iframe')?.remove();return;}
  if(details.querySelector('iframe'))return;
  // At most one active embedded worker per guide.
  for(const other of document.querySelectorAll('details.lesson-replay[open]'))if(other!==details){other.open=false;other.querySelector('iframe')?.remove();}
  const frame=document.createElement('iframe');frame.title='Interactive trace: '+(article.querySelector('h2')?.textContent||'lesson');frame.loading='lazy';frame.referrerPolicy='no-referrer';
  params.set('mode','display');params.set('curInstr','0');
  frame.src='/iframe-embed.html#'+params.toString();
  details.append(frame);
 });
 article.append(details);
}
