# Grupo 7
# Formato de codigo :
# Datos manejados -> español
# Codigo -> Ingles
# Estructura manejada: root\{data_folder}\{country}\{earthquake}

from pathlib import Path
from file_handler import (
    DATA_FOLDER,
    consolidate_data,
    data_to_dic,
    process_impact_data,
)

# Diccionario de actividad sismica (aka. terremotos)
earthquakes = {}


def main():
    folder = Path(DATA_FOLDER)

    # Verificacion inicial -> DATA_FOLDER existe y es un directorio
    if folder.exists() and folder.is_dir():
        # Carga los terremotos por region/pais en el diccionario
        for subfolder in folder.iterdir():
            if subfolder.is_dir():
                data_to_dic(folder / subfolder.name, earthquakes)

        # Filtra los archivos .csv y .png por cada terremoto
        for country in earthquakes:
            for earthquake in earthquakes[country]:
                earthquake.filter_data()

        consolidate_data(earthquakes)
        process_impact_data(earthquakes)

        print(earthquakes)


if __name__ == '__main__':
    main()