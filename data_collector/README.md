# Data Collector Service

## Overview
- The Data Collector consists of separate web scrapers that collect data on weather and wave conditions, as well as recent and historical pirate activity.
- The weather/wave scrapers are set up to run every time a user query is processed.
- The piracy scrapers are set up to run every 24 hours.
  - The NGA scraper, upon initial set up, scrapes a collection of 9000+ piracy incidents (1978-present).
  - The Maritime Exec scraper collects data from the 10 most recent articles on the Piracy News page.
  - The International Maritime Orginazion (IMO) scraper, scrapes IMO monthly report PDFs from the IMO website. It cannot scraper PDFs with no visible borders (older than July 2021). Individual testing for this scraper exists in \DeepSight-AI\tests\test_imo_scraper.py. To run tests, activate a venv, and run  pytest -v test_imo_scraper.py; to run against a specific PDF in fixtures, run pytest -vv test_imo_scraper.py -k "test_imo_report[Mmyy]"  
- Scrapers that were started but not finished can be found in `data_collector/src/core/unfinished_piracy_scrapers`.
  - There is also a file (`gdb.json`) that contains the output of the NGA scraper in case you need to see how it's formatted.

## Run Locally:
### Prerequisites:
- Python 3.12+ installed
- VS Code with Python extension
- Git 
- RabbitMQ server running (either locally or in Docker)
    - If you run the RMQ server locally you may need to verify the RMQ host and port since they may be different from what is set in the Docker compose file. 
- Navigate to module root: `cd path\to\deepsight_ai\data_collector`

    ### 1. Create a Python virtual environment (recommended, not required)
    - A virtual environment keeps your system path clean of any pip installs you do for this project.  This means anything installed will not affect other Python programs you have, helping to avoid version conflicts.  
    - In VS Code terminal, inside `data_collector`:
      - `python -m venv .venv`
        - `python`: invokes the Python interpreter
        - `-m`: a flag (or option) that tells Python to run a library module as a script
        - `venv`: the name of the module to run
        - `.venv`: the parameter passed to venv, which requires a <directory_path>.  The `.` tells unix-like systems this is a hidden folder. It is also convention.       
  - Activate your virtual environment:
      - `.venv\Scripts\activate`
      - In your terminal you should see (.venv) at the start of your terminal prompt.
  - Deactivate your virtual environment:
      - `deactivate`

  ### 2. Install requirements locally (Required)
  - In VS Code terminal:
    - `pip install -r requirements.txt`

  ### 3. (Optional) Load .env variables
  - .env is not tracked by git, so you will not get this file after cloning this repo.  
  - In VS Code terminal:
    - `cp .example.env .env`
      - `example.env` will not contain any private data, (ex. API keys, passwords, etc.), so when you execute the copy command above you may still need to add this into your `.env` file.  

  ### 4. Run the program
  - In VS Code terminal:
    - `python -m src.main`

  ### 5. Notes
  - .env file holds configuration values and should be included in .gitignore. API keys or other sensitive information goes here.
  - .example.env IS tracked by git and should not hold any sensitive information.  
  - config.py will access these values, and this module will use these configuration settings.  


## Run in Docker
### Prerequisites:
- Docker Desktop installed and running
- Navigate to project root: `cd path/to/deepsight_ai`
- Shortcut to build and run in detached mode: `docker compose --profile full up --build -d`
- Shortcut to close, but not lose data: `docker compose --profile full down`

    ### 1. Build Docker dev image
    - Run `docker-compose --profile webscraper build`.
        - This builds the image for the container with developer options that can be configured in docker-compose.override.yml file.
        - `--profile webscraper` will start only this container, but any profiles listed in the webscraper services profile list (found in `Docker-Compose.yml`) will start this module.  

    ### 2. (Option 1) Bring the Docker container up (development environment)
    - Run `docker-compose --profile webscraper up`.
        - Docker automatically checks for `Docker-Compose.override.yml`.  This one command will load both. 

    ### 3. (Option 2) 'Watch' the Docker container (development environment)
    - Run  `docker-compose --profile webscraper watch`.
        - Not all profiles have `watch` defined.  You can check the `Docker-Compose.override.yml` file to see which services do.
        - This option is only available in our development environment.  

    ### 4. (Option 3) Bring all containers up (development environment)
    - Run `docker-compose --profile full up`.

    ### 5. Run the Docker container (production environment, this will start all services)
    - Run `docker-compose -f docker-compose.yml up`.
        - The `-f` flag designates a specific file to spin up.  This will NOT load `Docker-Compose.override.yml`. 
            - You could run `docker-compose -f docker-compose.yml -f docker-compose.override.yml up` to load both manually (see notes).  This has the same effect as `docker-compose --profile full up`.
        - This will run the docker container.  any changes made to any files will require you to rebuild the image.

## 6. Notes
- The development environment will print logs and web-data out to a file inside `/data_collector/dev_output`.  This will not happen in production environment.
- If you delete the `dev_output` folder you will need to run `docker-compose --profile webscraper up --force-recreate webscraper` to reinitialize the bind mount.
    - If you do not force-recreate you will get a permissions error as the bind mount is tied to the inode, not a path or file name.
- Using the 'watch' configuration allows hot reloading of your code. Simply save your updates in one of the .py files and the container will restart with these changes.
    - If you make changes to one of the .yml files, .env file, or requirements.txt, you must rebuild your Docker image and re-run this step.
- When a `profile` is added to the Docker command, only services with that tag will start.
- To explicitly build using only specific Docker-Compose files:
    - The build order is dictated by the order of file (`-f`) parameters given when you run the `up` or `watch` commands.
    - ex:
      - `docker-compose --profile <profileTag> -f docker-compose.yml -f docker-compose.override.yml watch`
      - `-f docker-compose.yml` loads the Docker-Compose.yml file `-f docker-compose.override.yml` loads the dev configuration and overwrites values from Docker-Compose.yml.
      - The .env file is overwritten by values defined in YAML files.
