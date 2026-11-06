---
title: The Model Context Protocol (MCP)
tags: [mcp, tools, integration]
---
The Model Context Protocol (MCP) is an open protocol for connecting AI applications to tools and data. Instead of every application writing its own integration for every service, a service is wrapped once as an MCP server, and any MCP-capable client can use it.

## Clients and servers

An **MCP server** exposes capabilities. An **MCP client**, inside an application such as a chat app, an IDE or an agent, connects to one or more servers, discovers what they offer and passes it on to the model.

## What a server can offer

- **Tools:** actions the model can call, each with a name, a description and an input schema, just like tools defined directly in an API call.
- **Resources:** data the application can read and add to the context, such as files or database records.
- **Prompts:** reusable prompt templates the user can pick.

## Transports

Servers usually run either as a local process that talks to the client over standard input and output, or as a remote service reached over HTTP. Remote servers that act on a user's behalf need authentication, typically with OAuth.

## Why it matters for agents

MCP separates building tools from building agents. A team can publish one server for its internal API, and every agent in the organisation can use it. The design advice for tools still applies: clear names and descriptions, compact results and helpful errors matter just as much behind a protocol.
