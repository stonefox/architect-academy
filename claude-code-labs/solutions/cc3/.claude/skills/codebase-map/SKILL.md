---
name: codebase-map
description: Produce a concise map of a folder in this codebase (purpose, key files, entry points). Use when asked to explore, orient in, or summarise part of the repo.
context: fork
allowed-tools: Read, Grep, Glob
argument-hint: "[directory]"
---
Map the directory given in $ARGUMENTS (default: the repo root).

Use Glob to list files, Grep to find entry points and exports, and Read only where needed.
Return: one line of purpose per subfolder, the five most important files, and how the folders depend on each other.
Do not modify anything.
