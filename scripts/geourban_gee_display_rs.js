// Dados de EXIBIÇÃO para todos os municípios; estatísticas permanecem nas tabelas auditadas.
// Execute uma vez, não uma tarefa por município. Ajuste SEU_PROJETO.
var project = 'SEU_PROJETO';
var state = ee.FeatureCollection('projects/'+project+'/assets/RS_union_2024');
var source = ee.Image('projects/mapbiomas-public/assets/brazil/lulc/collection11/mapbiomas_brazil_collection11_coverage_v3');
var names=[];
for(var year=1985;year<=2025;year++) names.push('classification_'+year);
var classes=source.select(names);
var common=classes.mask().reduce(ee.Reducer.min())
 .and(classes.neq(0).reduce(ee.Reducer.min()))
 .and(classes.neq(27).reduce(ee.Reducer.min()));
// 1 urbano; 0 classe conhecida não urbana; 255 fora do domínio comum.
// Não exportar todas as classes: somente a informação necessária ao mapa.
var urban=classes.eq(24).toUint8().updateMask(common).clipToCollection(state).unmask(255);
var crs='PROJCS["GeoUrban LAEA",GEOGCS["GRS80",DATUM["GRS80",SPHEROID["GRS 1980",6378137,298.257222101]],PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]],PROJECTION["Lambert_Azimuthal_Equal_Area"],PARAMETER["latitude_of_center",-30],PARAMETER["longitude_of_center",-53],PARAMETER["false_easting",0],PARAMETER["false_northing",0],UNIT["metre",1]]';
print('Anos esperados: 41',urban.bandNames());
print('Limite estadual esperado: 1 feição',state.size());
// Retângulo fixo: evita unir novamente os 499 polígonos no servidor.
var extent=ee.Geometry.Rectangle([-57.65,-33.752,-49.69,-27.081],null,false);
Export.image.toDrive({image:urban,description:'GeoUrban_RS_urban_display_1985_2025',
 fileNamePrefix:'GeoUrban_RS_urban_display_1985_2025',region:extent,crs:crs,
 scale:30,maxPixels:1e10,fileFormat:'GeoTIFF',
 formatOptions:{cloudOptimized:true,noData:255}});
// A plataforma pode dividir o raster em arquivos; validar todos antes de montar mosaico.
// Ainda exige validação de exportação/performance estadual; não é resultado concluído.
