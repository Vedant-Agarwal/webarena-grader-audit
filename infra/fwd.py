"""Local TCP forwarders: 127.0.0.1:<local> -> <pod public ip:port> for the Magento site pods.

Magento's base URL is set to the stable local address, so the pod's changing public port does not matter.
Re-resolves the pod's current mapping (tcpmap.sh) on every new connection.
  infra/fwd.py   (reads FORWARDS below and infra/sites.sh)
"""
import asyncio, subprocess, time
from pathlib import Path

HERE = Path(__file__).parent
FORWARDS = {17770: "site_qwen_shopping", 17780: "site_qwen_shopping_admin",
            27770: "site_gptoss_shopping", 27780: "site_gptoss_shopping_admin",
            37770: "site_oracle_shopping", 37780: "site_oracle_shopping_admin",
            47770: "site_b_shopping", 47780: "site_b_shopping_admin",
            57770: "site_o_shopping", 57780: "site_o_shopping_admin",
            41770: "site_qwenmoe_shopping", 41780: "site_qwenmoe_shopping_admin",
            42770: "site_qwenthink_shopping", 42780: "site_qwenthink_shopping_admin",
            43770: "site_qwen14_shopping", 43780: "site_qwen14_shopping_admin",
            44770: "site_llama70_shopping", 44780: "site_llama70_shopping_admin",
            45770: "site_mistral24_shopping", 45780: "site_mistral24_shopping_admin",
            46770: "site_ernie_shopping", 46780: "site_ernie_shopping_admin",
            48770: "site_gptoss120med_shopping", 48780: "site_gptoss120med_shopping_admin"}
def sites():  # re-read on each lookup, so a replaced pod needs no restart
    return dict(l.strip().split("=") for l in open(HERE / "sites.sh") if l.startswith("site_"))


FORWARDS = {p: n for p, n in FORWARDS.items() if n in sites()}
_cache = {}


def target(name):
    pod = sites()[name]
    t, at = _cache.get(pod, (None, 0))
    if t and time.time() - at < 30:
        return t
    m = subprocess.run([str(HERE / "tcpmap.sh"), pod], capture_output=True, text=True).stdout.strip()
    if m:
        _cache[pod] = (m, time.time())
        return m
    return t


async def pipe(r, w):
    try:
        while data := await r.read(65536):
            w.write(data)
            await w.drain()
    except Exception:
        pass
    finally:
        w.close()


def handler(name):
    async def h(cr, cw):
        t = await asyncio.to_thread(target, name)
        if not t:
            cw.close(); return
        host, port = t.split(":")
        try:
            ur, uw = await asyncio.open_connection(host, int(port))
        except Exception:
            cw.close(); return
        await asyncio.gather(pipe(cr, uw), pipe(ur, cw))
    return h


async def main():
    servers = [await asyncio.start_server(handler(n), "127.0.0.1", p) for p, n in FORWARDS.items()]
    for p, n in FORWARDS.items():
        print(f"127.0.0.1:{p} -> {n} ({target(n)})", flush=True)
    await asyncio.gather(*(s.serve_forever() for s in servers))


asyncio.run(main())
