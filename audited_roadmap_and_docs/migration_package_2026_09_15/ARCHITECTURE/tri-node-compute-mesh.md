# Tri-Node Compute Mesh

The project explicitly constrains ASSISTAI Remote Control and related execution
capabilities to a three-node compute topology.

## Known design intent

- Three physical/compute nodes form the execution mesh.
- Remote-control capabilities must respect the physical topology.
- Work should be routed to appropriate nodes rather than treating the environment
  as an unconstrained single machine.
- Deployment and orchestration should expose node health/state.
- Future automation should be topology-aware.

## Missing authoritative details

The available context does not contain the exact node names, IP addresses,
hardware specifications, GPU inventory, network layout, or service placement
matrix. Those should be imported from the original project before production
deployment.
