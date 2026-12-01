"""Genera notas técnicas originales; no descarga ni copia documentación externa."""

import json
from pathlib import Path

BASE = Path(__file__).parent
TOPICS = {
    "asyncio": (
        "Concurrencia con asyncio.TaskGroup",
        "asyncio permite coordinar operaciones de entrada y salida sin bloquear el hilo principal. Una coroutine se define con async def y cede control mediante await. Desde Python 3.11, asyncio.TaskGroup agrupa tareas dentro de async with. create_task agenda una coroutine y al salir del contexto se espera a todas. Si una tarea falla con una excepción distinta de CancelledError, se cancelan las restantes y se agrupan los errores en ExceptionGroup. Para tareas independientes puede usarse asyncio.gather. No hay que ejecutar time.sleep dentro del bucle: usar await asyncio.sleep. El trabajo intensivo de CPU no se vuelve paralelo solamente por usar async. Para imponer un plazo se puede usar asyncio.timeout. Conviene liberar conexiones en bloques finally y no ocultar la cancelación.",
    ),
    "pathlib": (
        "Rutas portables con pathlib.Path",
        "pathlib representa rutas como objetos Path. El operador / combina directorios y archivos sin concatenar separadores manualmente. Path.read_text y Path.write_text aceptan encoding; especificar utf-8 evita depender de la configuración local. mkdir con parents=True y exist_ok=True crea directorios intermedios. glob y rglob permiten recorrer archivos por patrón; rglob es recursivo. exists comprueba existencia, is_file distingue archivos e is_dir directorios. resolve normaliza una ruta absoluta, pero los permisos del sistema siguen aplicándose. relative_to permite representar rutas respecto a un directorio raíz. Para archivos grandes es mejor abrir un stream que cargar todo con read_text. Una ruta recibida del usuario debe validarse antes de usarla para escribir fuera del directorio permitido.",
    ),
    "json": (
        "Serialización JSON con json",
        "json.loads convierte una cadena JSON en estructuras de Python; json.load lee desde un archivo. json.dumps serializa a texto y json.dump escribe a un stream. Los objetos JSON se convierten en dict, los arrays en list y null en None. ensure_ascii=False permite conservar caracteres acentuados y debe combinarse con archivos UTF-8. indent=2 facilita revisar el contenido. Un JSON inválido provoca JSONDecodeError; capturar esa excepción permite informar la ubicación del error. JSON no conserva automáticamente tipos como datetime, Decimal o Path: se necesita una conversión explícita. Nunca utilizar eval para interpretar JSON. Un esquema de validación adicional es necesario para verificar claves obligatorias y tipos esperados después del parseo.",
    ),
    "logging": (
        "Registro de eventos con logging",
        "logging permite emitir eventos con severidades DEBUG, INFO, WARNING, ERROR y CRITICAL. Cada módulo puede obtener su logger con logging.getLogger(__name__). La configuración básica se realiza una vez en el punto de entrada mediante basicConfig. Los handlers envían registros a consola o archivos y los formatters determinan el formato. logger.exception se utiliza dentro de un bloque except para incluir el traceback. Es preferible pasar argumentos separados al mensaje usando marcadores %s, evitando construir cadenas costosas cuando el nivel está desactivado. No deben registrarse claves de API ni datos sensibles. RotatingFileHandler limita el tamaño de los archivos mediante rotación. Una aplicación puede incorporar identificadores de solicitud para correlacionar eventos de una misma operación.",
    ),
    "sqlite3": (
        "Consultas parametrizadas con sqlite3",
        "sqlite3 conecta Python con una base SQLite almacenada en un archivo o en memoria. connect crea una conexión y execute permite ejecutar SQL. Para incorporar valores externos se usan placeholders de interrogación y una tupla de parámetros, por ejemplo execute('SELECT * FROM users WHERE id = ?', (user_id,)). Esto evita interpolar valores directamente en SQL y reduce el riesgo de inyección. Los placeholders representan valores y no nombres de tablas. commit confirma una transacción y rollback revierte cambios pendientes. El contexto de la conexión gestiona confirmación o rollback, pero no cierra automáticamente la conexión: hay que cerrarla explícitamente. executemany ejecuta una sentencia con múltiples conjuntos de parámetros. Los índices ayudan a búsquedas frecuentes, aunque agregan costo a las escrituras.",
    ),
    "argparse": (
        "Interfaces de consola con argparse",
        "argparse define interfaces de línea de comandos mediante ArgumentParser. add_argument registra parámetros posicionales u opciones como --output. type=int convierte un argumento numérico y choices restringe valores. parse_args devuelve un Namespace con los valores procesados. La ayuda se genera automáticamente con --help. Una opción con action='store_true' representa una bandera booleana. Los subparsers permiten implementar varios comandos en una misma aplicación. Los errores de sintaxis producen mensajes legibles y un código de salida distinto de cero. Los valores de configuración pueden combinar argumentos explícitos con variables de entorno. No conviene recibir contraseñas como argumentos porque pueden quedar expuestas en el historial del shell.",
    ),
    "dataclasses": (
        "Modelos de datos con dataclasses",
        "El decorador dataclass genera métodos habituales como __init__, __repr__ y comparación por campos. Las anotaciones describen los atributos, pero no validan sus tipos en ejecución. field(default_factory=list) crea una lista independiente para cada instancia y evita compartir un contenedor mutable. frozen=True impide la asignación normal de campos, aunque no vuelve inmutables los objetos anidados. asdict transforma una instancia en un diccionario de forma recursiva. __post_init__ puede realizar comprobaciones luego de inicializar los campos. Para configuración sencilla una dataclass evita escribir código repetitivo, mientras que una validación compleja puede requerir otra herramienta.",
    ),
    "collections": (
        "Conteos y colas con collections",
        "collections.Counter cuenta apariciones de elementos hashables y most_common devuelve los más frecuentes. defaultdict utiliza una fábrica para crear valores de claves ausentes, lo cual simplifica agrupar registros. deque permite insertar o retirar elementos en ambos extremos de forma eficiente. Una deque con maxlen mantiene una ventana de tamaño limitado y descarta elementos del extremo opuesto al llenarse. namedtuple define registros livianos accesibles por nombre. Estas estructuras complementan dict y list; elegir una depende de las operaciones más frecuentes. Para una cola con múltiples productores y consumidores en hilos es preferible queue.Queue, que aporta coordinación y bloqueo.",
    ),
    "unittest": (
        "Pruebas aisladas con unittest.mock",
        "unittest organiza pruebas en subclases de TestCase. Métodos cuyo nombre empieza con test se descubren automáticamente. assertEqual compara resultados y assertRaises verifica errores esperados. unittest.mock permite reemplazar dependencias externas durante una prueba. patch debe aplicarse al nombre usado en el módulo bajo prueba, no necesariamente al lugar donde se definió originalmente. Mock registra llamadas y permite configurar return_value o side_effect. Las pruebas de lógica pueden ejecutarse sin red; una prueba de integración separada debe verificar el contrato real con el servicio externo. Un mock que devuelve siempre el resultado esperado no demuestra que una API remota funcione.",
    ),
    "datetime": (
        "Fechas y zonas horarias con datetime",
        "datetime representa fechas y horas. Un datetime naive no contiene información suficiente de zona horaria; uno aware incluye tzinfo. Para registrar instantes de forma consistente se puede usar datetime.now(timezone.utc). zoneinfo.ZoneInfo permite convertir a zonas IANA como America/Argentina/Buenos_Aires y considerar reglas de horario estacional. astimezone convierte un instante a otra zona; replace(tzinfo=...) asigna una zona sin efectuar esa conversión. timedelta representa duraciones y permite sumar días o segundos. isoformat genera una representación de intercambio legible. Es importante no mezclar objetos naive y aware al comparar instantes.",
    ),
}
for slug, (title, body) in TOPICS.items():
    (BASE / "documents" / f"{slug}.md").write_text(f"# {title}\n\n{body}\n", encoding="utf-8")
cases = [
    ("¿Qué ocurre con las otras tareas si falla una coroutine en asyncio.TaskGroup?", "asyncio"),
    ("¿Cómo recorrer archivos recursivamente con pathlib y leerlos en UTF-8?", "pathlib"),
    ("¿Cómo conservar acentos al serializar JSON y detectar JSON inválido?", "json"),
    ("¿Cómo registrar una excepción con su traceback usando logging?", "logging"),
    ("¿Cómo evitar inyección SQL con parámetros en sqlite3?", "sqlite3"),
]
(BASE / "golden_set.json").write_text(
    json.dumps(
        [
            {
                "pregunta": q,
                "documento_id_esperado": f"{slug}.md",
                "documentos_relevantes": [f"{slug}.md"],
                "respuesta_esperada": TOPICS[slug][1],
            }
            for q, slug in cases
        ],
        ensure_ascii=False,
        indent=2,
    ),
    encoding="utf-8",
)
