## DeepSight-AI
DeepSight-AI monitors various data sources for ocean-specific risks to ships hosting aircraft landing pads and employs generative and Agentic AI to present risks and alerts to operators. 

### Modules
- Data Collector
    - Scrapes various websites for wave, weather, and piracy data; collects and hashes data

- Data Processor
    - Orchestrates data flow between all other services
    - Stores data, user input, and llm responses in a Postgres relational db
    - Validates data; triggers appropriate modules to ensure data is not out of date

- FastAPI Server
    - Layer between our backend and the UI

- Rag App
    - Generates response based on user query and stored website data

- React UI
    - Allows user to query the system based on MGRS coordinate(s) of user-created map markers
    - Generates reports of user queries and responses

- RabbitMQ
    - facilitates publisher/subscriber pattern communication between modules.  

## Docker
- Containers of modules, allows for standardized deployment of microservices
    - Useful docker commands.  These commands all need to be run from the project root as they start with the Docker-Compose.yml file.
        - `docker-compose --profile full up -d --build`
            - Builds and starts all containers.
            - This should be the only command you will need to get the whole system started.
            - The -d option just prevents logging from appearing in your terminal window. You can see logs in Docker Desktop.
            - If this does not work, or if you run into problems, the commands below may prove useful.
        - `docker-compose --profile <profile> up`
            - Starts all services that have <profile> listed in their profile list of the Docker-Compose file.
        - `docker-compose --profile <profile> stop`
            - Stops all running containers that have <profile> listed in their profile list of the Docker-Compose file.
        - `docker-compose --profile <profile> down`
            - Removes all images of services that have <profile> listed in their profile list of the Docker-Compose file.
        - `docker-compose --profile <profile> build`
            - Builds a new image based off of the Dockerfile in each service with that profile.
            - Needs to be done when code changes, if you add a new import (`pip install` something new), or make changes to the Dockerfile itself.
        - `docker system prune -a --volumes`
            - Will delete *all* unused images and volumes (At least it will try to...you may need to double-check since there are often volumes left 'hanging' after prune).
            
    - New profiles can be created, or unused profiles removed, just be sure to check the `depends on` block in the Docker-Compose file to ensure a services dependencies are included. 

    - While I would recommend using the compose file with profiles from above you can also build an image directly from the folder that contains the Dockerfile.
        - There may be incompatibilities as required services won't automatically start if you do this. You will need to make sure all required services are available and running.
        - You may also need environment variables that are currently being passed through the Docker-Compose file.  
        - `docker build`, `docker up`, etc. from the folder that contains the Dockerfile you're trying to build and run.

## Overall Data Flow
 - ![System Architecture](./sys_architecture.png)
