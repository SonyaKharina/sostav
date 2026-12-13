(() => {
 const menu=document.querySelector('.menu-toggle'), nav=document.querySelector('.main-nav');
 menu?.addEventListener('click',()=>{const open=menu.getAttribute('aria-expanded')==='true';menu.setAttribute('aria-expanded',String(!open));nav.classList.toggle('open',!open);menu.setAttribute('aria-label',open?'Открыть меню':'Закрыть меню');});
 const search=document.querySelector('#search');if(!search)return;
 const rubric=document.querySelector('#rubric'),material=document.querySelector('#material'),cards=[...document.querySelectorAll('[data-card]')],count=document.querySelector('#result-count'),empty=document.querySelector('#no-results');
 const params=new URLSearchParams(location.search);search.value=params.get('q')||''; if(params.has('search'))search.focus();
 const normalize=s=>s.toLocaleLowerCase('ru').replaceAll('ё','е').trim();
 function filter(){const words=normalize(search.value).split(/\s+/).filter(Boolean);let n=0;for(const card of cards){const ok=words.every(w=>normalize(card.dataset.search).includes(w))&&(!rubric.value||rubric.value===card.dataset.rubric)&&(!material.value||card.dataset.materials.split(' ').includes(material.value));card.hidden=!ok;if(ok)n++;}count.textContent=`Материалов: ${n}`;empty.hidden=n!==0||cards.length===0;}
 search.addEventListener('input',filter);rubric.addEventListener('change',filter);material.addEventListener('change',filter);document.querySelector('#reset').addEventListener('click',()=>{search.value='';rubric.value='';material.value='';filter();search.focus();});filter();
})();
