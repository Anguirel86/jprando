# Developer Documentation

This directory contains technical design documents, SNES reverse-engineering notes, and contribution guidelines for JPRando.

## Contents

| Document | Description |
| :--- | :--- |
| [**Contributing Guidelines**](./CONTRIBUTING.md) | Environment setup, code quality checks (Ruff, basedpyright, pytest), and pull request standards. |
| [**Unit Testing**](./unittest.md) | Instructions and conventions for running and writing unit tests. |
| [**Item Delivery Pipeline**](./item-delivery.md) | Dual-mailbox delivery loop, encoded item IDs, flag splitting, and indoor/outdoor pickup hooks. |
| [**Entrance Randomization**](./entrancerando.md) | Map graph model, coupled entrance shuffling, reachability validation, and ROM coordinate tables. |
| [**World Entity Tables (Outdoors)**](./entitytables.md) | Reverse-engineered WRAM parallel arrays, ROM placement/template tables, and OAM sprite handling. |
