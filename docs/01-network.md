# StageSignal cloud network architecture
StageSignal is a fictional event-streaming service. This handbook describes its demo environment and is not an operational reference for real infrastructure.

## Staging subnet and NAT routing
Staging encoding workers run in private subnets. They have no public IP addresses. For outbound requests to approved update services, the staging private route table sends IPv4 internet traffic through the staging NAT gateway. Public ingress is restricted to the load balancer and does not share the private worker security group.

## Ingest listener and connection ports
StageSignal accepts RTMPS on TCP 443 at the public ingest load balancer. The load balancer forwards authorized streams to the private ingest pool. Check the DNS alias and certificate before changing any listener. Source health is measured from inside the staging network so public ingress changes do not hide worker failures.

## Network addresses and isolation boundaries
The private staging VPC uses 10.60.0.0/16. Production uses an independent VPC and independent identity bindings. The staging route table must not contain a peering route to production. A read-only private endpoint exposes approved fixture downloads without requiring workers to connect to production.

## Egress allowlist review
StageSignal keeps the external package registry and approved status provider on the staging egress allowlist. The network service team owns review. If a request failed with a timeout, start with route-table and DNS checks rather than opening outbound rules broadly. Remove temporary destinations after the investigation.

## Worker service discovery
Private workers register with the staged service registry. Registration expires after the worker misses two health intervals. A new encoder joins the ready pool only after both the ingest probe and publish probe pass. This keeps a process with a valid IP address but a broken media path out of the routing table.
