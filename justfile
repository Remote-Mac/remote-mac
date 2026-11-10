set default-list := true

# Run the server
[working-directory("server")]
start:
    docker compose up --detach server

# Stop the server
[working-directory("server")]
stop:
    docker compose down

# Prepare for a clean rebuild
[working-directory("server")]
clean:
    - docker compose down
    - docker stop remote-mac-server
    - docker rm remote-mac-server
    - docker rmi remote-mac-server
