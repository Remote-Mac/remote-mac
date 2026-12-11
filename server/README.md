# The access management server for Remote Mac

## Deployment

`dev` is the default branch. Push changes there to build, test, and deploy the development environment. The [Build Remote Mac workflow](https://github.com/Remote-Mac/remote-mac/actions/workflows/build.yml) shows the build result for each commit.

When the team is ready to release, open a pull request with **base `main`** and **compare `dev`**. Merging it triggers the production build. Each environment picks up its branch after a successful build, so a push to `dev` leaves production on the current `main` release.
