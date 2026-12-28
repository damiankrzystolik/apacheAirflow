# Airflow dla nbp_etl

Airflow w Dockerze, który zamiast crona uruchamia projekt
[`nbp_etl`](../nbp_etl/README.md): pobiera kursy walut z API NBP do Oracle,
a potem przelicza je w dbt.

Ten plik opisuje tylko **uruchamianie** ETL-a. Kod, tabele i modele dbt opisuje
README w `nbp_etl`.

## Co robi DAG `nbp_etl`

Definicja: [`dags/nbp_etl.py`](dags/nbp_etl.py)

```
load_bronze  ->  dbt_build
```

| Zadanie       | Polecenie                 | Efekt                                                        |
|---------------|---------------------------|--------------------------------------------------------------|
| `load_bronze` | `python main.py --days 7` | surowy JSON z ostatnich 7 dni w tabeli `nbp_bronze_raw`      |
| `dbt_build`   | `dbt build`               | modele dbt i ich testy; startuje tylko po udanym `load_bronze` |

- **Kiedy:** od poniedziałku do piątku o 13:00 czasu polskiego (NBP publikuje tabelę A ok. 12:15).
- **Przy błędzie:** 2 ponowienia, co 10 minut.
- **Pominięte terminy:** nie są nadrabiane (`catchup=False`), ale każde uruchomienie
  pobiera 7 dni wstecz. Po dłuższej przerwie uzupełnij dane ręcznie (niżej).
- **Ponowne uruchomienie jest bezpieczne:** bronze używa `MERGE`, więc nie powstają duplikaty.

## Jak to jest połączone

```
 kontenery Airflow                                  Windows
 /opt/nbp_etl  (kod)      <---- montowanie ----     ../nbp_etl
 /opt/nbp_venv (pakiety)  <---- docker build ---    ../nbp_etl/uv.lock
 DB_USER, DB_PASS         <---- env_file -------    ../nbp_etl/.env
      |
      +-- host.docker.internal:1521 --> kontener hardcore_herman (Oracle, FREEPDB1)
```

- Zmiany w kodzie `nbp_etl` działają od razu, bez przebudowy obrazu.
- `DB_DSN` z `.env` (`localhost`) jest w kontenerze nadpisany, bo tam `localhost`
  oznacza sam kontener.
- dbt korzysta z [`dbt/profiles.yml`](dbt/profiles.yml), a nie z `~/.dbt/profiles.yml`.

## Uruchomienie

Wymagania: Docker Desktop, folder `nbp_etl` obok tego projektu z wypełnionym `.env`
i tabela bronze utworzona przez `init_db.py`.

```powershell
docker start hardcore_herman      # Oracle nie wstaje samo po restarcie Dockera
docker compose up -d --build
docker compose exec airflow-scheduler airflow dags unpause nbp_etl
```

Nowy DAG jest domyślnie **wstrzymany** i bez `unpause` nie ruszy o 13:00.
Wystarczy odblokować go raz, poleceniem albo przełącznikiem w UI.

Panel: <http://localhost:8080>

## Przydatne polecenia

```powershell
# uruchom teraz (DAG musi być odblokowany)
docker compose exec airflow-scheduler airflow dags trigger nbp_etl

# przebieg testowy z logami w terminalu; zapisuje do prawdziwej bazy
docker compose exec airflow-scheduler airflow dags test nbp_etl

# historia uruchomień
docker compose exec airflow-scheduler airflow dags list-runs nbp_etl

# błędy w plikach DAG
docker compose exec airflow-scheduler airflow dags list-import-errors

# uzupełnienie starszych danych, np. 30 dni
docker compose exec airflow-worker bash -c 'cd $NBP_ETL_HOME && $NBP_VENV/bin/python main.py --days 30'

# test połączenia dbt z Oracle
docker compose exec airflow-worker bash -c 'cd $NBP_ETL_HOME/dbt_nbp && $NBP_VENV/bin/dbt debug'
```

Po zmianie zależności w `nbp_etl` (`pyproject.toml`, `uv.lock`):
`docker compose up -d --build`

`docker compose down` zatrzymuje Airflow. Z opcją `-v` kasuje też jego bazę,
czyli historię uruchomień i ustawienia. Danych w Oracle żadne z nich nie rusza.

## Logi

| Folder                                            | Co zawiera                                          |
|---------------------------------------------------|-----------------------------------------------------|
| `logs/dag_id=nbp_etl/run_id=.../task_id=.../`     | przebieg ETL-a, osobny plik na każdą próbę zadania  |
| `logs/dag_processor/<data>/`                      | wczytywanie plików DAG, **nie** ich uruchomienia    |

Pierwszy folder powstaje przy pierwszym uruchomieniu z harmonogramu albo przez
`trigger`. Najwygodniej czytać te logi w panelu: DAG → uruchomienie → zadanie → Logs.

## Rozwiązywanie problemów

| Objaw                                   | Co sprawdzić                                                             |
|-----------------------------------------|--------------------------------------------------------------------------|
| DAG nie uruchamia się o 13:00           | czy jest odblokowany i czy komputer oraz Docker wtedy działały           |
| `load_bronze`: błąd połączenia z bazą   | `docker ps`: czy działa `hardcore_herman`                                |
| `ORA-01017`                             | `DB_USER` / `DB_PASS` w `../nbp_etl/.env`, potem `docker compose up -d`  |
| `ModuleNotFoundError`                   | obraz jest starszy niż `uv.lock`: `docker compose up -d --build`         |
| DAG-a nie ma na liście                  | `airflow dags list-import-errors`                                        |
