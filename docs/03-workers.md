# StageSignal encoding workers
The encoding worker pool processes rehearsal clips and live event streams. Capacity and health checks differ between staging and production.

## Kubernetes Worker Nodes system requirements
StageSignal Kubernetes Worker Nodes require four virtual CPUs, eight GB of memory, and thirty GB of available SSD storage. The container runtime must support the pinned image and the worker requires outbound access to its approved registry. Validate the node labels and workload identity before adding a new worker to the pool.

## GPU worker profile
The GPU worker profile is reserved for four-channel rehearsal transcodes and production workloads assigned to hardware acceleration. Standard worker nodes handle the baseline stereo audio and single-camera profile. Schedule the GPU class with the encoder-gpu node selector and record the device runtime version with the test results.

## Startup readiness probe
The readiness probe checks that the worker can read the rehearsal input and write a sample media segment. A responding HTTP port alone does not make the encoding worker ready. The scheduler leaves the worker out of the allocation pool until the full readiness check succeeds.

## Worker drain and retry behavior
Drain a worker by marking it unavailable for new streams and waiting for its active sessions to finish. In staging, the retry budget is three attempts per short rehearsal job. A live feed requires explicit handover to its preassigned backup. Capture the session ID and handover timestamp before transferring the event.

## Storage pressure
Temporary segments are written to worker SSD storage and removed after a publish acknowledgment. If free space falls below the reserve, workers finish already accepted short jobs and stop accepting new work. Investigate unpublished segments before clearing the temporary directory and compare the media gateway acknowledgments.
