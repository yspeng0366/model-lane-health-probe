
# model-lane-health-probe
A free, read‑only lane health detector for AI models – it only probes health, it never acts as a gateway, proxy, or fail‑over system.

## What it **doesn’t** do
1. **No fail‑over** – it never redirects traffic when a lane is down.  
2. **No request proxy** – it never forwards user requests to a model endpoint.  
3. **No business‑logic forwarding** – it never passes through any real payload; it only performs a tiny health‑check request.

### Difference from a full‑blown health gateway
A health gateway would *intercept* incoming requests, choose a healthy lane, and forward the request.  
`model-lane-health-probe` merely *reads* the status of each lane, aggregates the results and reports them. It never touches user traffic.

## Quick start
```bash
# Show a demo probe (no real network traffic)
python -m src --probe

# Run the test suite
python -m unittest discover -s tests -v
```

## Configuration
Copy the example file and edit the values for your environment:

```bash
cp config.example.yaml config.yaml
# edit config.yaml with real endpoints, models, and keys
```

The configuration is a very small subset of flat YAML – only simple key/value pairs and a list of lane dictionaries.

## Running a live probe (optional)
```bash
python -m src --live --config config.yaml
```
A transport layer must be supplied in code; if none is configured the CLI will exit with a helpful message.

## Tests
The test suite lives under `tests/`. It uses only the standard library (`unittest`) and contains **25+** test cases covering every public function.

## Example output (demo mode)
```
lane-a: up (123ms)
lane-b: degraded (n/a)
lane-c: down (n/a)

Summary:
  total: 3
  up: 1
  degraded: 1
  down: 1
  worst_latency_ms: 123
  all_up: False
```

## License
MIT – see the LICENSE file.

## Contact
maintainer@example.com  

---  
