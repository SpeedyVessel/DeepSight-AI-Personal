## Run Locally:
### Prerequisites:
- Python 3.12+ installed
- VS Code with Python extension
- Git 
- Navigate to module root: `cd path\to\deepsight_ai\data_collector`

    ### 1. Create a Python Virtual Environmen
    - In VS Code terminal, inside `data_collector`:
        - `python -m venv .venv`
    - Activate your virtual environment:
        - `.venv\Scripts\activate`
        - in your terminal you should see (.venv) at the start of your terminal prompt
    - Deactivate your virtual environment:
        - `deactivate`

    ### 2. Install requirements locally
    - in VS Code terminal `pip install -r requirements.txt`

    ### 3. (Optional) Load .env variables
    - in VS Code terminal  `cp .example.env .env`

    ### 4. Run the program
    - in VS Code terminal `python src/webscraper.py`

    ### 5. Notes
    - .env file holds configuration values and should be included in .gitignore, api keys or other sensitive information goes here
    - .example.env IS tracked by git and should not hold any sensitive information.  
    - config.py will access these values and webscraper.py will use these configuration settings.  


## Run in Docker
### Prerequisites:
- Docker Desktop installed and running
- Navigate to project root: `cd path/to/deepsight_ai`
  
    ### 1. Build docker dev image
    - run `docker-compose -f docker-compose.yml -f docker-compose.dev.yml build`
        - this builds the image for the container with developer options that can be configured in docker-compose.dev.yml file

    ### 2. (Option 1) Bring the docker container up (development environment)
    - run `docker-compose --profile webscraper up`

    ### 3. (Option 2) 'Watch' the docker container (development environment)
    - run  `docker-compose --profile webscraper watch`

    ### 4. (Option 3) Bring all containers up (development environment)
    - run `docker-compose --profile full up`  

    ### 5. Run the docker container (production environment, this will start all services)
    - run `docker-compose -f docker-compose.yml up`
        - this will run the docker container.  any changes made to any files will require you to rebuild the image

    ### 6. Notes
    - The development environment will print logs and web-data out to a `dev_output` folder inside `/data_collector` folder.  This will not happen in production environment.
    - If you delete this folder you will need to run `docker-compose --profile webscraper up --force-recreate webscraper` to reinitialize the bind mount
        - if you do not force-recreate you will get permissions error as the bind mount is tied to the inode not a path or file name
    - The docker-compose files are at this root level so if you run the previous commands indside `/data_collector` Docker will not find the compose files.
    - using the 'watch' configuration allows hot reloading of your code. Simply save your updates in one of the .py files and the container will restart with these changes
        - if you make changes to one of the .yml files, .env file, or requirements.txt you must rebuild your docker image and re-run this step
    - When a `profile` is added to the docker command only services with that tag will start.
    - The build order is dictated by the order of file (`-f`) parameters given when you run the `up` or `watch` commands
        - ex: `docker-compose --profile <profileTag> -f docker-compose.yml -f docker-compose.dev.yml watch` 
            - `-f docker-compose.yml` loads the Docker-Compose.yml file `-f docker-compose.dev.yml` loads the dev configuration and overwrites values from Docker-Compose.yml
            - The .env file is overwritten by values defined in YAML files
