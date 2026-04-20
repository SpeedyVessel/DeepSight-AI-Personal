## Run Locally:
### Prerequisites:
- Python 3.12+ installed
- VS Code with Python extension
- Git 
- RabbitMQ server running (either locally or in docker)
    - If you run the RMQ server locally you may need to verify the RMQ host and port since they maybe different than what is set in the docker compose file. 
- Navigate to module root: `cd path\to\deepsight_ai\data_collector`

    ### 1. Create a Python Virtual Environment (Recommended, not required)
    - A virtual envrionment keeps you system path clean of any pip installs you do for this project.  This means anything installed will not affect other python programs you have, helping to avoid version conflicts.  
    - In VS Code terminal, inside `data_collector`:
        - `python -m venv .venv`
            - `python`: invokes the python interpreter
            - `-m`: a flag (or option) that tells python to run a library module as a script
            - `venv`: the name of the module to run
            - `.venv`: the parameter passed to venv, which requries a <directory_path>.  The `.` tells unix-like systems this is a hidden folder, it is also convention.       
    - Activate your virtual environment:
        - `.venv\Scripts\activate`
        - in your terminal you should see (.venv) at the start of your terminal prompt
    - Deactivate your virtual environment:
        - `deactivate`

    ### 2. Install requirements locally (Required)
    - in VS Code terminal `pip install -r requirements.txt`

    ### 3. (Optional) Load .env variables
    - .env is not tracked by git, so you will not get this file after cloning this repo.  
    - in VS Code terminal  `cp .example.env .env`
        - `example.env` will not contain any private data, (eg. api keys, passwords, etc), so when you execute the copy command above you may still need to add this into your `.env` file.  

    ### 4. Run the program
    - in VS Code terminal `python -m src.main`

    ### 5. Notes
    - .env file holds configuration values and should be included in .gitignore, api keys or other sensitive information goes here
    - .example.env IS tracked by git and should not hold any sensitive information.  
    - config.py will access these values and this module will use these configuration settings.  


## Run in Docker
### Prerequisites:
- Docker Desktop installed and running
- Navigate to project root: `cd path/to/deepsight_ai`
- Shortcut to build and run in detached mode: docker compose --profile full up --build -d
- Shortcut to close, but not lose data: docker compose --profile full down

    ### 1. Build docker dev image
    - run `docker-compose --profile webscraper build`
        - this builds the image for the container with developer options that can be configured in docker-compose.override.yml file
        - `--profile webscraper` will start only this container, but any profiles listed in the webscraper services profile list (found in `Docker-Compose.yml`) will start this module.  

    ### 2. (Option 1) Bring the docker container up (development environment)
    - run `docker-compose --profile webscraper up`
        - Docker automatically checks for `Docker-Compose.override.yml`.  This one command will load both. 

    ### 3. (Option 2) 'Watch' the docker container (development environment)
    - run  `docker-compose --profile webscraper watch`
        - Not all profiles have `watch` defined.  You can check the `Docker-Compose.override.yml` file to see which services do.
        - This option is only available in our development environmnet.  

    ### 4. (Option 3) Bring all containers up (development environment)
    - run `docker-compose --profile full up`  

    ### 5. Run the docker container (production environment, this will start all services)
    - run `docker-compose -f docker-compose.yml up`
        - the `-f` flag designates a specific file to spin up.  This will NOT load `Docker-Compose.override.yml`. 
            - you could run `docker-compose -f docker-compose.yml -f docker-compose.override.yml up` to load both manually (see notes).  This has the same effect as `docker-compose --profile full up`
        - this will run the docker container.  any changes made to any files will require you to rebuild the image

## 6. Notes
- The development environment will print logs and web-data out to a file inside `/data_collector/dev_output`.  This will not happen in production environment.
- If you delete the `dev_output` folder you will need to run `docker-compose --profile webscraper up --force-recreate webscraper` to reinitialize the bind mount
    - if you do not force-recreate you will get permissions error as the bind mount is tied to the inode not a path or file name
- using the 'watch' configuration allows hot reloading of your code. Simply save your updates in one of the .py files and the container will restart with these changes
    - if you make changes to one of the .yml files, .env file, or requirements.txt you must rebuild your docker image and re-run this step
- When a `profile` is added to the docker command only services with that tag will start.
- To explicitely build using only specific docker-compose files:
    - The build order is dictated by the order of file (`-f`) parameters given when you run the `up` or `watch` commands
    - ex: `docker-compose --profile <profileTag> -f docker-compose.yml -f docker-compose.override.yml watch` 
        - `-f docker-compose.yml` loads the Docker-Compose.yml file `-f docker-compose.override.yml` loads the dev configuration and overwrites values from Docker-Compose.yml
        - The .env file is overwritten by values defined in YAML files
