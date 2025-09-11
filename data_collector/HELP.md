## Run Locally:
- Open VS Code terminal and navigate to `cd path\to\deepsight_ai\data_collector`

    ### 1. Create a Python Virtual Environmen
    - In VS Code terminal, inside `data_collector`:
        - python -m venv .venv
    - Activate your environment:
        - .venv\Scripts\activate

    ### 2. Install requirements locally
    - in VS Code terminal `pip install -r requirements.txt`

    ### 3. Run the program
    - in VS Code terminal `python data_collector/src/scraper.py

## Run in Docker
- Open VS code terminal and navigate to root `cd path/to/deepsight_ai` if terminal is not already there.  
- The docker-compose files are at this root level so if you run the following commands indside `/data_collector` Docker will not find the compose files.  

    ### 1. Build docker dev image
    - run `docker-compose -f docker-compose.dev.yml build`
        - this builds the image for the container with developer options that can be configured in docker-compose.dev.yml file

    ### 2. (Option 1) Run the docker container (production environment, this will start all services)
    - run `docker-compose -f docker-compose.dev.yml up`
        - this will run the docker container.  any changes made to any files will require you to rebuild the image

    ### 3. (Option 2) 'Watch' the docker container (development environment)
    - run  `docker-compose --profile <profileTag> -f docker-compose.yml -f docker-compose.dev.yml watch`
        - using the 'watch' configuration allows hot reloading of your code. Simply save your updates in one of the .py file and the container will restart with these changes
        - if you make changes to one of the .yml files, .env file, or requirements.txt you must rebuild your docker image and re-run this step
        - the `--profile <profileTag>` can be omitted to start all services, or, if only some services are wanted you can select a tag
        - refer to Docker-Compose.yml file for tags and groupings.  When a `profile` is added to the command only services with that tag will start.  

## .env file
- this file holds local variables that will be loaded at run time.  

    ### Customizing your run-time env
    - You can overwrite these values in a docker-compose file.  For instance: We want to scrape a website every 10 minutes, but for development we want to scrape every 1min or less

        #### example 
        - in Docker-Compose.dev.yml Find the `data_collector` service. 
        - find the `Environment` tag
        - change the `SCRAPE_INTERVAL_SECONDS=60` to the number of seconds you'd like to wait between scrapes
        - this overwrites the value `SCRAPE_INTERVAL_SECONDS=600` in our .env file at run-time
        - useful for ensuring your scraping loop and logging statements work, no need to wait 10min or change production code