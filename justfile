set default-list := true

# Apply Bootstrap styles from `app.scss` and remove unused CSS selectors
[working-directory("frontend-preprocessing")]
preprocess-frontend:
  npm ci

  npx sass --load-path=node_modules \
    --style=expanded --no-source-map \
    --quiet-deps --silence-deprecation=import \
    app.scss app.css

  npx purgecss --config purgecss.config.cjs

# Run the server
[working-directory("server")]
serve:
    uv run src/remote_mac_server/main.py
