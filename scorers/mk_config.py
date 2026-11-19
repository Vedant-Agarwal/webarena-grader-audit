"""Build a webarena-verified config from a run's run_config.json (the site URLs the run used)."""
import json, sys
used = json.load(open(sys.argv[1]))["urls"]
creds = {"__REDDIT__": {"username": "MarvelsGrantMan136", "password": "test1234"},
         "__SHOPPING__": {"username": "emma.lopez@gmail.com", "password": "Password.123"},
         "__SHOPPING_ADMIN__": {"username": "admin", "password": "admin1234"}}
env = {k: {"urls": [v], "active_url_idx": 0, "use_header_login": True, "credentials": creds[k]} for k, v in used.items()}
json.dump({"environments": env}, open(sys.argv[2], "w"), indent=1)
