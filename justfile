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


# Build the daemon
[working-directory("daemon")]
build-daemon:
    #!/usr/bin/env sh

    echo "Building binaries..."

    for GOOS in darwin linux; do
        for GOARCH in amd64 arm64; do
            export GOOS GOARCH
            go build -ldflags '-w' -o "build/remote-mac-daemon-${GOOS}-${GOARCH}" main.go &
        done
    done

    wait

    echo "Done building binaries"
