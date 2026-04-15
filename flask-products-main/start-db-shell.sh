#!/bin/bash

# Script to enter into the Postgres shell inside the Docker container

CONTAINER_NAME="flask_postgres_staging"
USER="flaskuser"
DB="flask_crud_db"

echo "Entering Postgres shell inside container: $CONTAINER_NAME"
docker exec -it $CONTAINER_NAME psql -U $USER -d $DB
