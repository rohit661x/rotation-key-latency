# When a local saving disappears in the whole model

In the OpenFHE ResNet20 profile with bootstrap budget 4/4, changing the eight stencil consumers in the first phase (seven convolutions and their transition) made the nine-call schedule cheaper to ship than the eight-call schedule. What matters to the client is *how the server stores keys across phases*.

| Setup policy on the same model and key pair | Eight-call tree | Nine-call tree |
| --- | ---: | ---: |
| Six phase files, including common setup and framing | 33,674,088,188 B | 33,560,834,648 B |
| One shared catalog across phases | 19,970,399,268 B | 19,970,399,268 B |

The **113,253,540-byte saving** in the phased policy comes entirely from the first map. The one key it drops is also present in a later phase. Both global inventories therefore require the same 175 physical indices. The shared-catalog row reports a single enrollment of the common catalog used by both schedules. It is not a pair of independent transfers.

Run `python3 studies/resnet20-upload/verify.py` from the repository root. The replay compares the recorded sender and receiver lengths and hashes, adds an eight-byte header per frame, and checks both unions against the published index sets. It does not transfer gigabytes of keys or reconstruct the original encrypted execution. Byte totals are application bytes on loopback; they exclude network headers, encryption of the transport, and the encrypted query. These are setup-byte observations on one profile, not inference-latency or classifier-accuracy results.

[Earlier native stage study and upstream model](../../docs/related-studies.md#ckks-with-a-resnet20-bootstrap-inventory) · [ConvMNIST client latency](../../README.md)
