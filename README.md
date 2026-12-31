# Liga y Copas 2027

Calculadora interactiva de fútbol argentino para Streamlit. El fixture de Primera incluye 30 equipos y 450 partidos. La fecha de cada jornada es una referencia semanal. El corte inicial es del 29 de diciembre de 2026.

## Cómo usarla

1. Elegí un club o dejá **Todos los clubes**. En **Partidos**, entrá al Apertura o Clausura y cargá resultados. Los botones L, E y V prueban 1–0, 0–0 y 0–1. También podés ingresar el marcador exacto.
2. En **Tablas**, compará Apertura, Clausura, Anual, promedios de 2027 y el arrastre a 2028. Tocá el nombre de un club para ver sus cuentas. **Por equipo** conserva las condiciones de victoria, empate y derrota y los cálculos de clasificación del proyecto original.
3. Para una prueba rápida elegí **Por rendimiento** o **Al azar** y tocá **Simular temporada**. Se respetan los resultados cargados y todas las elecciones compatibles con los participantes. Para otro escenario, borrá la simulación o deshacé el último cambio antes de completar de nuevo.
4. **Playoffs** y **Copas** permiten avanzar un club tocando su nombre, cargar goles, simular una instancia, abrir el cuadro y borrar desde una ronda. Elegir un ganador sin goles sólo determina el pase. Si cambia un participante se descartan los marcadores que dejan de corresponder a la llave.
5. En las series de dos partidos, los goles de ida, vuelta y penales se escriben en la fila del club que los hizo. La tanda se cuenta aparte. En una final con alargue, cargá el marcador al terminar el suplementario.
6. En **Caminos**, elegí el objetivo y filtrá por puntos. Abrí una vía para consultar un ejemplo de resultados propios. **Probabilidades** tiene una tabla resumida y otra completa. Se pueden ordenar por columna y elegir 1.000, 6.000 o 10.000 temporadas. El cálculo corre en el navegador.
7. En **Datos**, editá el arrastre y la fuerza de cada equipo. Un campo vacío de puntos indica que el club no jugó esa temporada. Un cero suma los 32 partidos. Dejá la fuerza vacía para usar el modelo automático.
8. **Exportar** guarda la vista como PNG o CSV cuando tiene datos tabulares. El JSON lleva la simulación completa, incluidos los sorteos y ajustes. Se puede abrir desde **Datos** o **Exportar**. El navegador intenta conservar el escenario y el tema en almacenamiento local. El JSON sirve para trasladarlo a otro dispositivo o para conservar varios escenarios.

## Jornada real

- [En vivo](https://calculadora-copas-2027.streamlit.app/?vista=vivo) registra hora argentina, goles, reloj si está disponible, global y tandas por separado. Se pueden comparar las tablas del Apertura, Clausura, Anual y promedios con los parciales o con los finales. Los playoffs y las copas quedan fuera de esas tablas. Los grupos internacionales con fixture completo se muestran durante sus partidos. Cada partido en curso queda aislado de los escenarios personales. Si falla la lectura, se retira el parcial hasta recibir una nueva confirmación. Se ocultan también parciales de consultas de hace más de 150 segundos.
- [Hoy](https://calculadora-copas-2027.streamlit.app/?vista=hoy) muestra qué se juega cada equipo según los resultados confirmados. Si no hay partidos, ofrece la próxima jornada registrada. Se puede elegir fecha y enfocar un club. Para la liga se elige octavos, Libertadores por la Anual, alguna copa por la Anual o ganar la Anual. Para eliminatorias se considera el partido de ida cuando está identificado. En grupos se usa el calendario completo de la competencia.
- Cada rama fija el signo del partido sin inventar los goles. Se distingue el rango por puntos al terminar la jornada del objetivo al cierre del torneo. Las condiciones de otras canchas se muestran cuando son suficientes incluso si quedan otros resultados abiertos. Las combinaciones mostradas pueden ser sólo una de varias maneras de conseguirlo. No se adjudica una clasificación por el orden alfabético. Las fechas sin horario se consideran referencias del proveedor.

## Instalación

Usá Python 3.12 y ejecutá estos comandos en la raíz del proyecto.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Para Streamlit Community Cloud, elegí la rama **main** y el archivo **app.py**.

## Actualización

- **datos_2027.json** contiene el corte, las 30 fechas, los puntos de años anteriores, los cruces y los bombos. Para actualizar un partido de liga, completá los dos goles de su fila, reemplazá el estado programado por finalizado y actualizá la fecha y hora de actualizado en formato ISO con hora argentina. En las filas de la Anual, la jornada 16 corresponde a la primera del Clausura.
- **GitHub Actions** ejecuta [Resultados 2027](https://github.com/federozen/calculadora-copas-2027/actions/workflows/resultados.yml) a los minutos 07, 22, 37 y 52 de cada hora. Puede haber demoras del servicio. Sigue funcionando aunque Streamlit esté inactivo y la computadora esté apagada. Para adelantar una consulta usá **Run workflow** en la rama **main**.
- **fuente.py** lee las jornadas de ESPN para la Liga, los dos playoffs, Copa Argentina, Libertadores, Sudamericana, Supercopa Argentina y Supercopa Internacional. Recupera el día anterior y revisa el calendario una vez por día para traer reprogramaciones, cruces y correcciones. El cierre se determina por el estado del partido. Los resultados parciales quedan fuera. Los partidos de prueba de 2025 sólo se consultan en la verificación manual o tras cambios de código.
- **marcadores_2027.json** es el archivo generado por la tarea. Se guarda ante novedades, cambios de disponibilidad o en el control diario. No se edita a mano. Un error de red no borra los marcadores anteriores. La tarea no necesita claves de ESPN.
- **sincronizar.py** vincula cada registro con un torneo y dos equipos. Separa los penales del marcador, invierte los goles de la vuelta y mantiene los playoffs fuera de la Anual y los promedios. Los partidos que no se pueden identificar quedan para revisión. El fixture de grupos entra al simulador cuando están identificados los 8 grupos y sus 96 cruces. Para las llaves se toman los cruces publicados. El orden futuro del cuadro es provisorio hasta conocer los emparejamientos.
- **app.py** conserva el corte más reciente entre la copia local, el archivo publicado y la sesión. En cada sesión activa revisa el estado del servidor cada 30 segundos. La copia remota se reutiliza hasta dos minutos.
- **jornada.py** mantiene un monitor compartido en el proceso de Streamlit. Durante 2027 usa un reloj de un minuto con actividad y de cinco minutos en reposo. Si se cierra la última pestaña, sigue en segundo plano mientras Streamlit esté despierto. Si se suspende, sigue funcionando la tarea de GitHub, que puede demorarse. El monitor arranca al reabrir la aplicación. Consulta ESPN con la fecha de Argentina y revisa los días contiguos por los cambios de fecha. Conserva los finales recientes en memoria y deja el archivo permanente a cargo de GitHub. El resultado guardado y las correcciones de la redacción prevalecen. Para desactivar la actualización externa definí la variable de entorno LPF_AUTO=0.
- En **Datos** se ven la hora de la última ejecución correcta cuando GitHub la informa, el último guardado, los partidos identificados, los resultados y las incidencias. En [GitHub Actions](https://github.com/federozen/calculadora-copas-2027/actions/workflows/resultados.yml) se puede consultar la hora de cada ejecución, incluso cuando no hubo novedades. Si faltan partidos o hay un fallo de escritorio, prevalece el resultado de la redacción en **datos_2027.json**.
- Las correcciones de copas se cargan en simulador.resultados. La clave une el código del torneo, la ronda y la posición desde cero. Se indican los nombres en a y b, los goles en g y la tanda en pen. La vuelta se guarda en el mismo orden de equipos de la ida. Para grupos se usa copas y para sorteos oficiales se admite cuadros en la raíz. El servidor nunca publica las simulaciones de los lectores.

## Respaldo de marcadores de Google

El monitor admite un respaldo de Google Apps Script que puede funcionar con Streamlit suspendido. Para verificar su estado usá **Datos**. La línea **Respaldo de Google** aparece solamente si se configuró el enlace en el servidor. Muestra la hora de la última consulta, la cobertura y la cantidad de ciclos. El respaldo y la consulta directa leen ESPN. Si ESPN se interrumpe, ambos pueden perder cobertura.

- **respaldo.gs** es el código del proyecto de Apps Script. **instalar** hace una lectura inicial y crea un único activador para **actualizar** cada cinco minutos. La función **doGet** sólo lee el resumen deportivo ya almacenado. No admite operaciones de escritura ni direcciones elegidas por el visitante. No usa correo, planillas ni archivos del usuario.
- **respaldo_url.txt** contiene únicamente la URL pública de la implementación web de ese proyecto. Se admite una dirección HTTPS de Google Apps Script terminada en /exec. No se necesitan claves de acceso en el repositorio. Sin ese archivo, se mantienen las tareas de GitHub y Streamlit.
- La aplicación exige que el último control tenga menos de 15 minutos. Si falla la consulta directa de un torneo, acepta un parcial de respaldo de hasta seis minutos y medio, identificado con su propia hora. Un marcador confirmado tiene prioridad. Los resultados recientes se conservan en Google hasta cuatro días. GitHub mantiene el histórico.
- [Cuentas de la primera fecha](https://calculadora-copas-2027.streamlit.app/?vista=hoy&fecha=1). Con el parámetro fecha se puede abrir la próxima jornada identificada de una fecha de Liga de 1 a 30.

## Controles

Las pruebas se ejecutan con `python -m unittest discover`. Para actualizar el archivo local usá `python fuente.py` y después `python sincronizar.py` para validar las identidades. El control de cobertura se ejecuta con `python fuente.py --control`.

## Cómo leer los resultados

- Los 16 primeros de cada torneo disputan octavos. La Anual sólo suma las 30 fechas regulares. En la vista de temporada se compara por puntos, diferencia de gol y goles a favor. La simulación proyecta localía del mejor ubicado en octavos y cuartos de liga, con semifinales y final neutrales. El cuadro previo al cierre es provisorio.
- Para el descenso se divide la suma de puntos por los partidos efectivamente computables. Gimnasia de Mendoza arrastra sólo 2026. Deportivo Madryn y Godoy Cruz empiezan en 2027. Baja primero el peor promedio y luego el último por puntos entre los demás. Si hay empate se indica el desempate. Cuando se simula, el sistema elige un desenlace entre los empatados. En el arrastre 2028 se excluyen los dos descensos del escenario si están definidos. Los futuros ascendidos quedan fuera de esa proyección.
- La proyección internacional parte de los campeones de los dos torneos y la Copa Argentina, tres plazas de Libertadores por la Anual y seis para la Sudamericana. El último de los que entran por la Anual va a fase previa. Se contempla el corrimiento por bicampeón y el cupo adicional del campeón continental argentino. En caso de repetición, la plaza de Copa Argentina pasa al club de Primera mejor ubicado de la copa que todavía pueda recibirla. Para empates en la misma ronda se usa el orden de la Anual. Se considera el padrón de Primera de 2027 y, al cierre, se excluyen los descensos definidos. No se simulan los ascensos del año siguiente.
- **Los cupos de 2028, las localías y los desempates de la liga son hipótesis de trabajo** basadas en las condiciones publicadas y el reglamento anterior. El orden del cuadro nacional posterior a octavos es una proyección. Revisá el reglamento de 2027 al publicarse. En el panel de cuentas, las garantías por la Anual son sobre el reparto vigente de la simulación y los campeones ya incorporados.
- Los cruces iniciales de Copa Argentina, Libertadores y Sudamericana provienen de los sorteos. En la Sudamericana 2027 la primera fase se disputa con ida y vuelta. Los cuatro perdedores de fase 3 de Libertadores ingresan a los grupos de Sudamericana. En grupos se usan los bombos, las restricciones de país y los criterios directos. Si se simula un desempate sin datos de tarjetas suficientes se resuelve al azar. La vista de cuentas mantiene los empates sin resolver cuando no hay sustento para decidirlos.
- Una estimación de 0% o 100% describe lo que pasó en la muestra. Para una afirmación matemática usá **Por equipo**. Si filtrás por un total final de puntos, el denominador pasa a ser el número de temporadas que llegaron a ese puntaje. Las muestras chicas tienen mayor variación. Para cada partido se ocultan los resultados con menos de 20 casos. En otras canchas se muestran los cruces que tienen una diferencia apreciable en la muestra. Son asociaciones, sin interpretación causal.

## Modelo de rendimiento

La opción automática utiliza un modelo estadístico local. No necesita una clave de IA ni envía escenarios a terceros. Para la liga, se toman los puntos de 2026 y se moderan con 16 partidos a 1,35 puntos por partido. Los recién ascendidos parten de 1,18. Esta referencia se combina con los resultados confirmados de 2027, con un peso previo de 16 partidos. El nivel editable va de 0,70 a 2,10. Para otros participantes se usa una función decreciente del ranking CONMEBOL o una referencia para los que carecen de ranking.

Los goles siguen distribuciones de Poisson independientes. La relación de fuerzas elevada a 0,94 escala las dos medias de gol, de 1,34 y 1,01 con localía y de 1,16 en cancha neutral. Una tanda abierta da la misma chance a cada equipo. Son parámetros de simulación sin calibración predictiva externa. En **Al azar** se equiparan los tres signos en cada partido y se genera un marcador compatible. Las tablas de probabilidad siempre completan lo pendiente por rendimiento. Se usa una semilla reproducible para el análisis Monte Carlo y sorteos guardados para cada escenario.

## Fuentes de la edición

- [Fixture de la LPF](https://www.ligaprofesional.ar/notas/primera/2026/12/22/se-conocio-el-fixture-2027/) y [sorteo de AFA](https://www.afa.com.ar/es/posts/sorteo-de-la-liga-profesional-2027).
- [Arrastre para los promedios](https://promediosinfo.com/liga/argentina_e_2026.html) y [referencia reglamentaria LPF 2026](https://www.ligaprofesional.ar/wp-content/uploads/2026/01/Reglamento-Torneos-LPF-Primera-2026-1.pdf).
- [Sorteo de la Copa Argentina](https://www.copaargentina.org/es/news/12025_Se-sorteo-la-Fase-Final-de-la-decimoquinta-edicion.html) y [clasificación a las dos supercopas](https://www.tycsports.com/liga-profesional-de-futbol/todos-los-torneos-y-copas-del-futbol-argentino-en-2027-como-se-jugaran-y-que-titulos-estaran-en-disputa-id776535.html).
- [Libertadores](https://gol.conmebol.com/libertadores/es/noticias/conmebol-libertadores-2027-cruces-fases-1-y-2), [Sudamericana](https://gol.conmebol.com/sudamericana/es/noticias/conmebol-sudamericana-2027-primera-fase) y [ranking de clubes](https://cdn.conmebol.com/wp-content/uploads/2026/12/Ranking-de-Clubes-Conmebol-2027-1.pdf).
- [Manual Libertadores 2027](https://cdn.conmebol.com/wp-content/uploads/2026/12/CL-ES-Manual-de-Clubes-2027-Version-Digital.pdf) y [manual Sudamericana 2027](https://cdn.conmebol.com/wp-content/uploads/2026/12/CS-ES-Manual-de-Clubes-2027-Version-Digital.pdf).
- [Bombos de Libertadores](https://mobile.ole.com.ar/futbol-internacional/libertadores/copa-libertadores-2027-rivales-river-boca-bombos-grupos_0_80bHfyLivs.html) y [clasificados de Argentina y Brasil en Sudamericana](https://movil.ole.com.ar/futbol-internacional/sudamericana/copa-sudamericana-clasificados-fase-grupos-mapa-river_0_ywJI8ivw08.html).
- La comparación de funciones se hizo sobre la [versión interactiva de SimuLPF](https://simulpf.netlify.app/) del 29/12/2026. Los cálculos usan un motor propio.
