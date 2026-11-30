let pixelZoom=1,pixelX=0,pixelY=0,pixelDrag=null;
function positionPixels(){document.querySelectorAll('#pixelstage img').forEach(img=>img.style.transform=`translate(${pixelX}px,${pixelY}px) scale(${pixelZoom})`);}
function updatePixels(){
 const year=+$('year').value,code=$('city').value;
 const rows=selected(),maps=rows.map(row=>PIXEL_CATALOG[row.code]).filter(Boolean);
 const territory=maps.reduce((sum,row)=>sum+row.territory_pixels,0),excluded=maps.reduce((sum,row)=>sum+row.excluded_territory_pixels,0);
 if(maps.length===rows.length&&territory){$('coverage').textContent=`Área com dados comparáveis nos 41 anos nesta seleção: ${fmt(rows.reduce((sum,row)=>sum+row.valid_ha,0))} hectares, nas tabelas auditadas. No mapa detalhado, ${fmt(100*excluded/territory,4)}% dos pixels municipais não têm dados comparáveis em todos os anos e aparecem como sem dados. Essa porcentagem mede disponibilidade, não a precisão da classificação.`;}
 const metadata=PIXEL_CATALOG[code];
 const available=Boolean(metadata);
 document.querySelectorAll('.pixel-detail').forEach(el=>el.hidden=!available);
 $('pixelcity').value=code;
 if(!available){
  const name=DATA.find(row=>row.code===code)?.name;
  $('pixelintro').textContent=name?`O mapa detalhado de ${name} ainda não está disponível. Os indicadores e mapas de totais municipais abaixo já acompanham sua seleção.`:'Selecione um município para ver onde a urbanização aconteceu. Use o seletor deste painel, o filtro Município no topo ou clique em um município no mapa de cores abaixo.';
  $('pixelstats').textContent=`Detalhe anual disponível para ${Object.keys(PIXEL_CATALOG).length} municípios · 1985–2025 · resolução de 30 metros.`;
  return;
 }
 const entry=metadata.years.find(row=>row.year===year);
 if($('pixelbefore').dataset.code!==code){pixelZoom=1;pixelX=0;pixelY=0;positionPixels();}
 $('pixelbefore').dataset.code=code;
 $('pixelbefore').src=`${metadata.directory}/1985.png?v=3`;
 $('pixelbefore').alt=`${metadata.municipality}: área urbana em 1985`;
 $('pixelyear').textContent=year+' · comparação';
 $('pixelafter').src=`${metadata.directory}/${year}.png?v=3`;
 $('pixelafter').alt=`${metadata.municipality} em ${year}: urbano inicial, novas áreas urbanas e saídas da classe urbana`;
 $('pixelstats').textContent=`Em ${year}, ${metadata.municipality} tinha ${fmt(entry.urban_ha)} hectares classificados como urbanos. ${fmt(entry.new_since_1985_ha)} hectares desse total não eram urbanos em 1985.`+(entry.no_longer_urban_ha>0?` Outros ${fmt(entry.no_longer_urban_ha)} hectares que eram urbanos em 1985 aparecem em outra classe no ano escolhido.`:'')+(metadata.excluded_territory_pixels>0?' Parte do território não possui dados comparáveis em todos os anos; veja as limitações abaixo.':'');
 $('pixelintro').textContent=`${metadata.municipality} · ${year}. Fonte: MapBiomas Coleção 11, 30 m; limites IBGE 2024. Laranja destaca onde há área urbana que não existia em 1985.`;
}
DATA.filter(row=>PIXEL_CATALOG[row.code]).sort((a,b)=>a.name.localeCompare(b.name,'pt-BR')).forEach(row=>$('pixelcity').add(new Option(row.name,row.code)));
$('pixelcity').onchange=()=>{const row=DATA.find(row=>row.code===$('pixelcity').value);if(row)choose(row);};
$('pixelswipe').oninput=()=>{$('pixeloverlay').style.clipPath=`inset(0 0 0 ${$('pixelswipe').value}%)`;$('splitline').style.left=$('pixelswipe').value+'%';};$('pixelswipe').value='0';$('pixelswipe').oninput();
$('zoomin').onclick=()=>{pixelZoom=Math.min(6,pixelZoom*1.35);positionPixels();};$('zoomout').onclick=()=>{pixelZoom=Math.max(1,pixelZoom/1.35);if(pixelZoom===1){pixelX=0;pixelY=0;}positionPixels();};$('zoomreset').onclick=()=>{pixelZoom=1;pixelX=0;pixelY=0;positionPixels();};
$('pixelviewport').onpointerdown=e=>{pixelDrag={x:e.clientX,y:e.clientY,px:pixelX,py:pixelY};$('pixelviewport').setPointerCapture(e.pointerId);};$('pixelviewport').onpointermove=e=>{if(!pixelDrag)return;pixelX=pixelDrag.px+e.clientX-pixelDrag.x;pixelY=pixelDrag.py+e.clientY-pixelDrag.y;positionPixels();};$('pixelviewport').onpointerup=$('pixelviewport').onpointercancel=()=>pixelDrag=null;
const renderWithVisuals=render;render=function(){renderWithVisuals();updatePixels();};['year','city','region','metric'].forEach(id=>$(id).addEventListener('change',updatePixels));updatePixels();
