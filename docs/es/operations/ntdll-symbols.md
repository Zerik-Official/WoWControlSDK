# Tabla de símbolos de ntdll

`tools/ntdll_symbol_table.py` genera la tabla de rutinas privadas de ntdll que usa el manual map del inyector. El inyector registra la imagen mapeada con `LdrpHandleTlsData` y `RtlInsertInvertedFunctionTable` para que Windows inicialice el TLS de todos los hilos y valide los manejadores de excepciones. Sus RVA cambian en cada build de Windows, así que la tabla se indexa por el GUID y Age del PDB del registro CodeView de la imagen.

## Estructura

La implementación está en `tools/ntdll_symbol_table/`:

| Módulo | Función |
| --- | --- |
| `config.py` | Rutas, constantes y firmas de bytes de respaldo |
| `model.py` | Tipos `Section`, `CodeView` y `NtdllBuild` |
| `pe.py` | Parser PE32 mínimo y lectores por rangos locales o HTTP |
| `symbols.py` | Envoltorio de dbghelp y resolución de símbolos |
| `scan.py` | Búsqueda de firmas y volcado de RVA |
| `winbindex.py` | Índice público de builds x86 de ntdll |
| `header.py` | Generador del header C++ |
| `generate.py` | Resolución de builds y generación de la tabla |
| `cli.py` | Interfaz de línea de comandos |

`tools/ntdll_symbol_table.py` es un launcher delgado que mantiene los comandos existentes.

## Requisitos

- Python 3.10 o posterior.
- `dbghelp.dll` y `symsrv.dll` con la misma arquitectura que el intérprete. La carpeta por defecto es `C:\Program Files (x86)\Windows Kits\10\Debuggers\x64`; usa `--dbghelp` para cambiarla.
- Red la primera vez que se necesite un PDB o el archivo de Winbindex. Ambos se guardan en caché local.

## Comandos

```bash
python -I tools\ntdll_symbol_table.py --help
python -I tools\ntdll_symbol_table.py codeview C:\Windows\SysWOW64\ntdll.dll
python -I tools\ntdll_symbol_table.py lookup name LdrpHandleTlsData RtlInsertInvertedFunctionTable
python -I tools\ntdll_symbol_table.py lookup addr 51183 39cea
python -I tools\ntdll_symbol_table.py scan --file C:\Windows\SysWOW64\ntdll.dll --dump 51183 39cea
python -I tools\ntdll_symbol_table.py --work-dir C:\Users\Zerik\AppData\Local\Temp\opencode\pdb-work\gen generate --jobs 12
```

Desde `tools/` el paquete también se ejecuta con `python -m ntdll_symbol_table` (sin `-I`, porque el modo aislado no añade el directorio actual a `sys.path`).

`codeview` muestra el nombre, GUID, Age, timestamp y tamaño de imagen del PDB. `lookup` resuelve nombres o RVA con el PDB oficial. `scan` informa de las firmas de respaldo y opcionalmente vuelca los primeros 48 bytes en los RVA indicados. `generate` descarga las imágenes x86 conocidas, resuelve ambos símbolos con sus PDB y escribe el header.

## Salida generada

`generate` escribe `src/injector/manualmap/NtdllSymbolTable.h`:

```cpp
struct NtdllSymbolEntry
{
    GUID guid;
    DWORD age;
    DWORD handleTlsDataRva;
    DWORD insertInvertedFunctionTableRva;
};
```

Una entrada solo se acepta si el GUID y Age del PDB cargado coinciden con el CodeView del binario y ambos RVA caen dentro de `.text`. Las builds que fallan esas comprobaciones se informan como omitidas. El header no tiene comentarios, según las reglas de C++ del proyecto.

## Regeneración

Vuelve a ejecutar `generate` cuando salga una nueva build de Windows, o pasa `--file` para añadir un `ntdll.dll` local y `--refresh` para descargar de nuevo el índice de Winbindex. La salida es determinista: las entradas se ordenan por versión de Windows y después por clave CodeView.

## Integración actual

El inyector lee el registro CodeView del ntdll cargado, busca su GUID y Age en la tabla generada y convierte los RVA guardados en direcciones. Si no hay entrada, resuelve los símbolos con dbghelp cuando está definido `_NT_SYMBOL_PATH` y después usa las firmas de bytes. Si ninguno de los tres métodos resuelve ambas rutinas, el mapeo falla antes de modificar el juego y el inyector reintenta con `LoadLibrary`.

La tabla generada contiene 335 builds. Algunas entradas del índice público se omitieron porque el servidor de símbolos devolvió 503 o 404; volver a ejecutar `generate` con menos descargas en paralelo recupera las que fueron limitadas, usando la caché local de PDB.
