#!/usr/bin/env python
"""
Class Relationship Analysis Server

A simple web server that:
1. Analyzes the codebase on each request
2. Serves an interactive D3.js visualization of class relationships
3. Groups classes by package with auto-resizing boxes

Usage:
    python server.py [--port PORT] [--host HOST]

Then open http://localhost:8080 in your browser.
"""

import os
import sys
import json
import argparse
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

# Add parent directory to path
script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, script_dir)

from analyzer import analyze_codebase


# HTML template with embedded D3.js visualization
HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Class Relationships - Live Analysis</title>
    <script src="https://d3js.org/d3.v7.min.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, sans-serif;
            background: #1a1a2e;
            color: #eee;
            overflow: hidden;
        }
        #container { display: flex; height: 100vh; }
        #sidebar {
            width: 320px;
            background: #16213e;
            padding: 15px;
            overflow-y: auto;
            border-right: 1px solid #0f3460;
        }
        #graph { flex: 1; position: relative; }
        h1 { font-size: 18px; margin-bottom: 15px; color: #e94560; }
        h2 { font-size: 14px; margin: 15px 0 10px; color: #0f4c75; border-bottom: 1px solid #0f3460; padding-bottom: 5px; }

        .node circle { stroke: #fff; stroke-width: 2px; cursor: pointer; }
        .node text { font-size: 11px; fill: #eee; pointer-events: none; }
        .node.highlighted circle { stroke: #e94560; stroke-width: 3px; }
        .node.dimmed circle { opacity: 0.2; }
        .node.dimmed text { opacity: 0.2; }

        .link { fill: none; stroke-opacity: 0.4; }
        .link.inherits { stroke: #4ecdc4; stroke-width: 2.5px; }
        .link.instantiates { stroke: #ff6b6b; stroke-width: 1.5px; }
        .link.factory { stroke: #ff9f43; stroke-width: 1.5px; stroke-dasharray: 6,3; }
        .link.uses { stroke: #ffd93d; stroke-width: 1px; stroke-dasharray: 4,2; }
        .link.returns { stroke: #95e1d3; stroke-width: 1px; stroke-dasharray: 2,2; }
        .link.used_with { stroke: #74b9ff; stroke-width: 1px; stroke-dasharray: 3,3; }
        .link.dynamic_isinstance { stroke: #a29bfe; stroke-width: 1px; stroke-dasharray: 1,2; }
        .link.highlighted { stroke-opacity: 1; stroke-width: 3px !important; }
        .link.dimmed { stroke-opacity: 0.05; }

        .package-box {
            fill: none;
            stroke-width: 2px;
            stroke-dasharray: 5,5;
            rx: 10;
            ry: 10;
        }
        .package-box.contracts { stroke: #f9ed69; }
        .package-box.modular { stroke: #e94560; }
        .package-box.tui { stroke: #4ecdc4; }

        .package-label {
            font-size: 14px;
            font-weight: bold;
            fill: #888;
        }
        .package-label.contracts { fill: #f9ed69; }
        .package-label.modular { fill: #e94560; }
        .package-label.tui { fill: #4ecdc4; }

        .package-drag-handle {
            cursor: grab;
            fill: rgba(255,255,255,0.1);
            stroke: rgba(255,255,255,0.3);
            stroke-width: 1px;
            rx: 4;
            ry: 4;
        }
        .package-drag-handle:hover {
            fill: rgba(255,255,255,0.2);
            stroke: rgba(255,255,255,0.5);
        }
        .package-drag-handle.dragging {
            cursor: grabbing;
            fill: rgba(255,255,255,0.3);
        }
        .package-drag-icon {
            fill: rgba(255,255,255,0.5);
            pointer-events: none;
        }

        .tooltip {
            position: absolute;
            background: #16213e;
            border: 1px solid #0f3460;
            padding: 12px;
            border-radius: 5px;
            font-size: 12px;
            pointer-events: none;
            opacity: 0;
            transition: opacity 0.2s;
            max-width: 350px;
            z-index: 1000;
        }
        .tooltip.visible { opacity: 1; }
        .tooltip h3 { color: #e94560; margin-bottom: 5px; }
        .tooltip .file { color: #888; font-size: 11px; margin-bottom: 8px; }
        .tooltip .module-tag {
            display: inline-block;
            padding: 2px 6px;
            border-radius: 3px;
            font-size: 10px;
            margin-bottom: 5px;
        }
        .tooltip .module-contracts { background: #f9ed69; color: #000; }
        .tooltip .module-modular { background: #e94560; }
        .tooltip .module-tui { background: #4ecdc4; color: #000; }

        #controls {
            position: absolute;
            top: 10px;
            right: 10px;
            background: #16213e;
            padding: 10px;
            border-radius: 5px;
            z-index: 100;
        }
        #controls button {
            background: #0f3460;
            color: #eee;
            border: none;
            padding: 5px 10px;
            margin: 2px;
            border-radius: 3px;
            cursor: pointer;
            font-size: 12px;
        }
        #controls button:hover { background: #1a4a7a; }
        #controls button.active { background: #e94560; }
        .control-group { margin: 5px 0; }
        .control-label { font-size: 11px; color: #888; margin-bottom: 3px; }

        #search {
            width: 100%;
            padding: 8px;
            margin-bottom: 10px;
            background: #1a1a2e;
            border: 1px solid #0f3460;
            color: #eee;
            border-radius: 4px;
        }
        #search:focus { outline: none; border-color: #e94560; }

        #stats {
            font-size: 11px;
            color: #888;
            margin-bottom: 10px;
            padding: 8px;
            background: #1a1a2e;
            border-radius: 4px;
        }
        #stats .stat-row { margin: 3px 0; }
        #stats .stat-label { color: #666; }
        #stats .stat-value { color: #4ecdc4; font-weight: bold; }

        #refresh-btn {
            width: 100%;
            padding: 10px;
            margin-bottom: 15px;
            background: #e94560;
            color: white;
            border: none;
            border-radius: 4px;
            cursor: pointer;
            font-size: 14px;
            font-weight: bold;
        }
        #refresh-btn:hover { background: #ff6b6b; }
        #refresh-btn:disabled { background: #666; cursor: not-allowed; }

        .class-item {
            padding: 6px 10px;
            margin: 3px 0;
            background: #1a1a2e;
            border-radius: 3px;
            cursor: pointer;
            font-size: 13px;
            display: flex;
            align-items: center;
            gap: 8px;
        }
        .class-item:hover { background: #2a2a4e; }
        .class-item.selected { background: #e94560; color: white; }
        .class-dot {
            width: 10px;
            height: 10px;
            border-radius: 50%;
            flex-shrink: 0;
        }

        .package-section {
            margin-bottom: 15px;
        }
        .package-header {
            padding: 8px 10px;
            border-radius: 4px;
            font-weight: bold;
            margin-bottom: 5px;
        }
        .package-header.contracts { background: rgba(249, 237, 105, 0.2); color: #f9ed69; }
        .package-header.modular { background: rgba(233, 69, 96, 0.2); color: #e94560; }
        .package-header.tui { background: rgba(78, 205, 196, 0.2); color: #4ecdc4; }

        .legend { margin-top: 20px; padding-top: 15px; border-top: 1px solid #0f3460; }
        .legend-item { display: flex; align-items: center; gap: 8px; margin: 5px 0; font-size: 12px; }
        .legend-section { margin-top: 10px; }
        .legend-section-title { font-size: 11px; color: #888; margin-bottom: 5px; text-transform: uppercase; }
    </style>
</head>
<body>
    <div id="container">
        <div id="sidebar">
            <h1>Class Relationships</h1>
            <button id="refresh-btn" onclick="refreshAnalysis()">Refresh Analysis</button>
            <div id="stats"></div>
            <input type="text" id="search" placeholder="Search classes...">
            <div id="class-list"></div>
            <div class="legend">
                <h2>Legend</h2>
                <div class="legend-section">
                    <div class="legend-section-title">Package Boxes</div>
                    <div class="legend-item">
                        <svg width="30" height="15"><rect x="1" y="1" width="28" height="13" fill="none" stroke="#f9ed69" stroke-width="2" stroke-dasharray="3,3" rx="3"/></svg>
                        contracts/
                    </div>
                    <div class="legend-item">
                        <svg width="30" height="15"><rect x="1" y="1" width="28" height="13" fill="none" stroke="#e94560" stroke-width="2" stroke-dasharray="3,3" rx="3"/></svg>
                        modular/
                    </div>
                    <div class="legend-item">
                        <svg width="30" height="15"><rect x="1" y="1" width="28" height="13" fill="none" stroke="#4ecdc4" stroke-width="2" stroke-dasharray="3,3" rx="3"/></svg>
                        tui/
                    </div>
                </div>
                <div class="legend-section">
                    <div class="legend-section-title">Relationships</div>
                    <div class="legend-item">
                        <svg width="30" height="10"><line x1="0" y1="5" x2="30" y2="5" stroke="#4ecdc4" stroke-width="2.5"/></svg>
                        Inherits
                    </div>
                    <div class="legend-item">
                        <svg width="30" height="10"><line x1="0" y1="5" x2="30" y2="5" stroke="#ff6b6b" stroke-width="1.5"/></svg>
                        Instantiates
                    </div>
                    <div class="legend-item">
                        <svg width="30" height="10"><line x1="0" y1="5" x2="30" y2="5" stroke="#ff9f43" stroke-width="1.5" stroke-dasharray="6,3"/></svg>
                        Factory
                    </div>
                    <div class="legend-item">
                        <svg width="30" height="10"><line x1="0" y1="5" x2="30" y2="5" stroke="#ffd93d" stroke-width="1" stroke-dasharray="4,2"/></svg>
                        Uses
                    </div>
                    <div class="legend-item">
                        <svg width="30" height="10"><line x1="0" y1="5" x2="30" y2="5" stroke="#74b9ff" stroke-width="1" stroke-dasharray="3,3"/></svg>
                        Used With
                    </div>
                </div>
            </div>
        </div>
        <div id="graph">
            <div id="controls">
                <div class="control-group">
                    <div class="control-label">View</div>
                    <button onclick="resetZoom()">Reset Zoom</button>
                    <button onclick="toggleLabels()">Toggle Labels</button>
                    <button onclick="releaseAllNodes()">Release Nodes</button>
                </div>
                <div class="control-group">
                    <div class="control-label">Layout</div>
                    <button id="btn-auto-layout" onclick="toggleAutoLayout()">Auto Layout</button>
                    <button onclick="applyAutoLayout()">Re-layout</button>
                </div>
                <div class="control-group">
                    <div class="control-label">Filter Relationships</div>
                    <button id="btn-inherits" class="active" onclick="toggleRelType('inherits')">Inherits</button>
                    <button id="btn-instantiates" class="active" onclick="toggleRelType('instantiates')">Instantiates</button>
                    <button id="btn-factory" class="active" onclick="toggleRelType('factory')">Factory</button>
                    <button id="btn-uses" class="active" onclick="toggleRelType('uses')">Uses</button>
                    <button id="btn-used_with" class="active" onclick="toggleRelType('used_with')">Used With</button>
                </div>
                <div class="control-group">
                    <button onclick="clearSelection()">Clear Selection</button>
                </div>
            </div>
        </div>
    </div>
    <div class="tooltip" id="tooltip"></div>

    <script>
        // Data will be injected here
        let classData = __CLASS_DATA__;
        let relationshipData = __RELATIONSHIP_DATA__;
        let stats = __STATS__;

        // Visibility filters
        const visibleRelTypes = { inherits: true, instantiates: true, factory: true, uses: true, returns: true, used_with: true };

        let nodes, allLinks, link, node, labels, simulation, svg, g, zoom;
        let packageBoxes, packageLabels, packageDragHandles;
        let packageOffsets = {}; // Track offset from initial positions
        let showLabels = true;
        let selectedNode = null;
        let autoLayoutMode = true; // Start with auto layout enabled

        // Package colors
        const packageColors = {
            contracts: '#f9ed69',
            modular: '#e94560',
            tui: '#4ecdc4'
        };

        function initGraph() {
            d3.select('#graph svg').remove();

            // Build nodes
            nodes = classData.map((c, i) => ({
                id: i,
                name: c.name,
                file: c.file,
                bases: c.bases,
                module: c.module
            }));

            const nameToId = {};
            nodes.forEach((n, i) => { nameToId[n.name] = i; });

            // Build links
            allLinks = relationshipData
                .map(r => ({
                    source: nameToId[r.from],
                    target: nameToId[r.to],
                    type: r.type
                }))
                .filter(l => l.source !== undefined && l.target !== undefined);

            // Build relationship index
            window.relIndex = {};
            relationshipData.forEach(r => {
                if (!window.relIndex[r.from]) window.relIndex[r.from] = { outgoing: [], incoming: [] };
                if (!window.relIndex[r.to]) window.relIndex[r.to] = { outgoing: [], incoming: [] };
                window.relIndex[r.from].outgoing.push({ to: r.to, type: r.type });
                window.relIndex[r.to].incoming.push({ from: r.from, type: r.type });
            });

            updateStats();
            buildClassList();

            // Setup D3
            const width = document.getElementById('graph').clientWidth;
            const height = document.getElementById('graph').clientHeight;

            svg = d3.select('#graph')
                .append('svg')
                .attr('width', width)
                .attr('height', height);

            // Arrow markers
            const defs = svg.append('defs');
            const relColors = {
                inherits: '#4ecdc4', instantiates: '#ff6b6b', factory: '#ff9f43',
                uses: '#ffd93d', returns: '#95e1d3', used_with: '#74b9ff',
                dynamic_isinstance: '#a29bfe'
            };

            Object.entries(relColors).forEach(([type, color]) => {
                defs.append('marker')
                    .attr('id', `arrow-${type}`)
                    .attr('viewBox', '0 -5 10 10')
                    .attr('refX', 20)
                    .attr('refY', 0)
                    .attr('markerWidth', 6)
                    .attr('markerHeight', 6)
                    .attr('orient', 'auto')
                    .append('path')
                    .attr('d', 'M0,-5L10,0L0,5')
                    .attr('fill', color);
            });

            g = svg.append('g');

            zoom = d3.zoom()
                .scaleExtent([0.1, 4])
                .on('zoom', (event) => g.attr('transform', event.transform));

            svg.call(zoom);

            // Package boxes (drawn first, behind nodes)
            const packagesGroup = g.append('g').attr('class', 'packages');

            const packages = ['contracts', 'modular', 'tui'];
            packageBoxes = {};
            packageLabels = {};
            packageDragHandles = {};

            // Initialize package offsets (for tracking package movement)
            packages.forEach(pkg => {
                if (!packageOffsets[pkg]) {
                    packageOffsets[pkg] = { x: 0, y: 0 };
                }
            });

            packages.forEach(pkg => {
                // Box
                packageBoxes[pkg] = packagesGroup.append('rect')
                    .attr('class', `package-box ${pkg}`)
                    .attr('fill', 'rgba(0,0,0,0.1)');

                // Label
                packageLabels[pkg] = packagesGroup.append('text')
                    .attr('class', `package-label ${pkg}`)
                    .text(pkg + '/');

                // Drag handle (rectangle with grip icon)
                const handleGroup = packagesGroup.append('g')
                    .attr('class', 'package-handle-group')
                    .attr('data-package', pkg);

                packageDragHandles[pkg] = {
                    group: handleGroup,
                    rect: handleGroup.append('rect')
                        .attr('class', 'package-drag-handle')
                        .attr('width', 60)
                        .attr('height', 20),
                    // Grip dots icon
                    icon: handleGroup.append('g').attr('class', 'package-drag-icon')
                };

                // Add grip dots (2x3 grid)
                const iconG = packageDragHandles[pkg].icon;
                for (let row = 0; row < 2; row++) {
                    for (let col = 0; col < 3; col++) {
                        iconG.append('circle')
                            .attr('cx', 20 + col * 8)
                            .attr('cy', 7 + row * 6)
                            .attr('r', 2);
                    }
                }

                // Add drag behavior to handle
                handleGroup.call(d3.drag()
                    .on('start', (event) => packageDragStarted(event, pkg))
                    .on('drag', (event) => packageDragged(event, pkg))
                    .on('end', (event) => packageDragEnded(event, pkg)));
            });

            // Initial positions by package
            const packagePositions = {
                contracts: { x: width * 0.15, y: height * 0.5 },
                modular: { x: width * 0.5, y: height * 0.5 },
                tui: { x: width * 0.85, y: height * 0.5 }
            };

            // Apply any existing offsets to positions
            Object.keys(packagePositions).forEach(pkg => {
                packagePositions[pkg].x += packageOffsets[pkg].x;
                packagePositions[pkg].y += packageOffsets[pkg].y;
            });

            nodes.forEach(n => {
                const pos = packagePositions[n.module] || packagePositions.modular;
                n.x = pos.x + (Math.random() - 0.5) * 200;
                n.y = pos.y + (Math.random() - 0.5) * 300;
            });

            // Force simulation - no zone containment, just grouping
            simulation = d3.forceSimulation(nodes)
                .force('link', d3.forceLink(allLinks).id(d => d.id).distance(60).strength(0.3))
                .force('charge', d3.forceManyBody().strength(-120))
                .force('collision', d3.forceCollide().radius(30))
                .force('x', d3.forceX(d => packagePositions[d.module]?.x || width/2).strength(0.08))
                .force('y', d3.forceY(d => packagePositions[d.module]?.y || height/2).strength(0.03));

            // Draw links
            link = g.append('g')
                .selectAll('line')
                .data(allLinks)
                .enter().append('line')
                .attr('class', d => `link ${d.type}`)
                .attr('marker-end', d => `url(#arrow-${d.type})`);

            // Draw nodes
            node = g.append('g')
                .selectAll('g')
                .data(nodes)
                .enter().append('g')
                .attr('class', 'node')
                .call(d3.drag()
                    .on('start', dragstarted)
                    .on('drag', dragged)
                    .on('end', dragended));

            node.append('circle')
                .attr('r', d => {
                    if (d.bases.includes('ABC') || d.name.includes('Base')) return 12;
                    if (d.name.includes('Module')) return 8;
                    return 10;
                })
                .attr('fill', d => getNodeColor(d));

            labels = node.append('text')
                .attr('dx', 15)
                .attr('dy', 4)
                .text(d => d.name);

            // Tooltip
            const tooltip = document.getElementById('tooltip');

            node.on('mouseover', (event, d) => {
                const rels = window.relIndex[d.name] || { outgoing: [], incoming: [] };
                let relHtml = '';
                if (rels.outgoing.length > 0 || rels.incoming.length > 0) {
                    relHtml = '<div style="margin-top:8px;font-size:11px;">';
                    if (rels.outgoing.length > 0) {
                        relHtml += `<div><strong>Out:</strong> ${rels.outgoing.slice(0,3).map(r => r.to).join(', ')}${rels.outgoing.length > 3 ? '...' : ''}</div>`;
                    }
                    if (rels.incoming.length > 0) {
                        relHtml += `<div><strong>In:</strong> ${rels.incoming.slice(0,3).map(r => r.from).join(', ')}${rels.incoming.length > 3 ? '...' : ''}</div>`;
                    }
                    relHtml += '</div>';
                }

                tooltip.innerHTML = `
                    <h3>${d.name}</h3>
                    <span class="module-tag module-${d.module}">${d.module}</span>
                    <div class="file">${d.file}</div>
                    ${d.bases.length ? `<div style="margin-top:5px;">Extends: ${d.bases.join(', ')}</div>` : ''}
                    ${relHtml}
                `;
                tooltip.style.left = (event.pageX + 10) + 'px';
                tooltip.style.top = (event.pageY - 10) + 'px';
                tooltip.classList.add('visible');
            })
            .on('mouseout', () => tooltip.classList.remove('visible'))
            .on('click', (event, d) => highlightNode(d.name));

            simulation.on('tick', () => {
                link
                    .attr('x1', d => d.source.x)
                    .attr('y1', d => d.source.y)
                    .attr('x2', d => d.target.x)
                    .attr('y2', d => d.target.y);

                node.attr('transform', d => `translate(${d.x},${d.y})`);

                updatePackageBoxes();
            });

            updateLinkVisibility();

            // Apply auto layout on load if enabled
            if (autoLayoutMode) {
                document.getElementById('btn-auto-layout').classList.add('active');
                setTimeout(() => applyAutoLayout(), 100);
            }
        }

        function updatePackageBoxes() {
            const padding = 40;

            ['contracts', 'modular', 'tui'].forEach(pkg => {
                const pkgNodes = nodes.filter(n => n.module === pkg);
                if (pkgNodes.length === 0) {
                    packageBoxes[pkg].attr('width', 0).attr('height', 0);
                    if (packageDragHandles[pkg]) {
                        packageDragHandles[pkg].group.attr('transform', 'translate(-1000,-1000)');
                    }
                    return;
                }

                const minX = d3.min(pkgNodes, d => d.x) - padding;
                const maxX = d3.max(pkgNodes, d => d.x) + padding;
                const minY = d3.min(pkgNodes, d => d.y) - padding;
                const maxY = d3.max(pkgNodes, d => d.y) + padding;

                packageBoxes[pkg]
                    .attr('x', minX)
                    .attr('y', minY)
                    .attr('width', maxX - minX)
                    .attr('height', maxY - minY);

                packageLabels[pkg]
                    .attr('x', minX + 10)
                    .attr('y', minY + 20);

                // Position drag handle at top center of box
                if (packageDragHandles[pkg]) {
                    const handleX = (minX + maxX) / 2 - 30; // Center the 60px wide handle
                    const handleY = minY - 25; // Above the box
                    packageDragHandles[pkg].group.attr('transform', `translate(${handleX},${handleY})`);
                }
            });
        }

        // Package drag state
        let packageDragState = null;

        function packageDragStarted(event, pkg) {
            event.sourceEvent.stopPropagation();
            packageDragHandles[pkg].rect.classed('dragging', true);

            // Calculate center of all nodes in this package
            const pkgNodes = nodes.filter(n => n.module === pkg);
            const centerX = d3.mean(pkgNodes, d => d.x);
            const centerY = d3.mean(pkgNodes, d => d.y);

            packageDragState = {
                pkg: pkg,
                startX: event.x,
                startY: event.y,
                centerX: centerX,
                centerY: centerY,
                nodeOffsets: pkgNodes.map(n => ({
                    node: n,
                    dx: n.x - centerX,
                    dy: n.y - centerY
                }))
            };

            // Pause simulation
            simulation.alphaTarget(0);
        }

        function packageDragged(event, pkg) {
            if (!packageDragState) return;

            const dx = event.x - packageDragState.startX;
            const dy = event.y - packageDragState.startY;

            // Move all nodes in this package
            packageDragState.nodeOffsets.forEach(({ node, dx: nodeDx, dy: nodeDy }) => {
                node.fx = packageDragState.centerX + dx + nodeDx;
                node.fy = packageDragState.centerY + dy + nodeDy;
            });

            // Restart simulation briefly to update visuals
            simulation.alpha(0.1).restart();
        }

        function packageDragEnded(event, pkg) {
            if (!packageDragState) return;

            packageDragHandles[pkg].rect.classed('dragging', false);

            // Calculate final position
            const dx = event.x - packageDragState.startX;
            const dy = event.y - packageDragState.startY;
            const newCenterX = packageDragState.centerX + dx;
            const newCenterY = packageDragState.centerY + dy;

            // Check for overlap with other packages and find valid position
            const finalPos = findNonOverlappingPosition(pkg, newCenterX, newCenterY);

            // Apply final position to all nodes
            const adjustDx = finalPos.x - newCenterX;
            const adjustDy = finalPos.y - newCenterY;

            packageDragState.nodeOffsets.forEach(({ node, dx: nodeDx, dy: nodeDy }) => {
                node.x = packageDragState.centerX + dx + adjustDx + nodeDx;
                node.y = packageDragState.centerY + dy + adjustDy + nodeDy;
                node.fx = node.x;
                node.fy = node.y;
            });

            // Update stored offset for this package
            const width = document.getElementById('graph').clientWidth;
            const height = document.getElementById('graph').clientHeight;
            const basePositions = {
                contracts: { x: width * 0.15, y: height * 0.5 },
                modular: { x: width * 0.5, y: height * 0.5 },
                tui: { x: width * 0.85, y: height * 0.5 }
            };
            packageOffsets[pkg] = {
                x: finalPos.x - basePositions[pkg].x,
                y: finalPos.y - basePositions[pkg].y
            };

            packageDragState = null;
            simulation.alpha(0.3).restart();
        }

        function getPackageBounds(pkg) {
            const pkgNodes = nodes.filter(n => n.module === pkg);
            if (pkgNodes.length === 0) return null;

            const padding = 50;
            return {
                minX: d3.min(pkgNodes, d => d.x) - padding,
                maxX: d3.max(pkgNodes, d => d.x) + padding,
                minY: d3.min(pkgNodes, d => d.y) - padding,
                maxY: d3.max(pkgNodes, d => d.y) + padding,
                centerX: d3.mean(pkgNodes, d => d.x),
                centerY: d3.mean(pkgNodes, d => d.y),
                width: (d3.max(pkgNodes, d => d.x) - d3.min(pkgNodes, d => d.x)) + padding * 2,
                height: (d3.max(pkgNodes, d => d.y) - d3.min(pkgNodes, d => d.y)) + padding * 2
            };
        }

        function findNonOverlappingPosition(pkg, targetX, targetY) {
            const packages = ['contracts', 'modular', 'tui'];
            const otherPackages = packages.filter(p => p !== pkg);

            // Get bounds of other packages
            const otherBounds = otherPackages.map(p => getPackageBounds(p)).filter(b => b !== null);

            // Get size of dragged package
            const pkgNodes = nodes.filter(n => n.module === pkg);
            const padding = 50;
            const pkgWidth = (d3.max(pkgNodes, d => d.x) - d3.min(pkgNodes, d => d.x)) + padding * 2;
            const pkgHeight = (d3.max(pkgNodes, d => d.y) - d3.min(pkgNodes, d => d.y)) + padding * 2;

            // Check if target position overlaps with any other package
            function checkOverlap(cx, cy) {
                const halfW = pkgWidth / 2;
                const halfH = pkgHeight / 2;
                const testBounds = {
                    minX: cx - halfW,
                    maxX: cx + halfW,
                    minY: cy - halfH,
                    maxY: cy + halfH
                };

                for (const other of otherBounds) {
                    // Check for overlap (with 20px gap)
                    const gap = 20;
                    if (testBounds.maxX + gap > other.minX &&
                        testBounds.minX - gap < other.maxX &&
                        testBounds.maxY + gap > other.minY &&
                        testBounds.minY - gap < other.maxY) {
                        return true;
                    }
                }
                return false;
            }

            // If no overlap, return target position
            if (!checkOverlap(targetX, targetY)) {
                return { x: targetX, y: targetY };
            }

            // Find closest non-overlapping position by testing in expanding circles
            const step = 30;
            for (let radius = step; radius < 500; radius += step) {
                for (let angle = 0; angle < Math.PI * 2; angle += Math.PI / 8) {
                    const testX = targetX + Math.cos(angle) * radius;
                    const testY = targetY + Math.sin(angle) * radius;
                    if (!checkOverlap(testX, testY)) {
                        return { x: testX, y: testY };
                    }
                }
            }

            // Fallback: return target position anyway
            return { x: targetX, y: targetY };
        }

        function getNodeColor(node) {
            if (node.module === 'contracts') return '#f9ed69';
            if (node.module === 'tui') return '#4ecdc4';
            if (node.name.includes('Mixin')) return '#845ec2';
            if (node.bases.includes('ABC') || node.name.includes('Base')) return '#f9ed69';
            if (node.file.includes('/api/')) return '#e94560';
            return '#95e1d3';
        }

        function updateStats() {
            document.getElementById('stats').innerHTML = `
                <div class="stat-row"><span class="stat-label">Classes:</span> <span class="stat-value">${stats.total_classes}</span></div>
                <div class="stat-row"><span class="stat-label">Relationships:</span> <span class="stat-value">${stats.total_relationships}</span></div>
                ${Object.entries(stats.by_module || {}).map(([k, v]) =>
                    `<div class="stat-row" style="padding-left:10px;">${k}: <span class="stat-value">${v}</span></div>`
                ).join('')}
            `;
        }

        function buildClassList() {
            const container = document.getElementById('class-list');
            container.innerHTML = '';

            ['contracts', 'modular', 'tui'].forEach(pkg => {
                const pkgClasses = classData.filter(c => c.module === pkg);
                if (pkgClasses.length === 0) return;

                const section = document.createElement('div');
                section.className = 'package-section';

                const header = document.createElement('div');
                header.className = `package-header ${pkg}`;
                header.textContent = `${pkg}/ (${pkgClasses.length})`;
                section.appendChild(header);

                pkgClasses.sort((a, b) => a.name.localeCompare(b.name)).forEach(c => {
                    const item = document.createElement('div');
                    item.className = 'class-item';
                    item.dataset.name = c.name;
                    const color = getNodeColor({ name: c.name, bases: c.bases, file: c.file, module: c.module });
                    item.innerHTML = `<div class="class-dot" style="background:${color}"></div>${c.name}`;
                    item.onclick = () => highlightNode(c.name);
                    section.appendChild(item);
                });

                container.appendChild(section);
            });
        }

        function dragstarted(event, d) {
            if (!event.active) simulation.alphaTarget(0.1).restart();
            d.fx = d.x;
            d.fy = d.y;
        }

        function dragged(event, d) {
            d.fx = event.x;
            d.fy = event.y;
        }

        function dragended(event, d) {
            if (!event.active) simulation.alphaTarget(0);
            // Keep node fixed where dropped
        }

        function highlightNode(name) {
            selectedNode = name;
            document.querySelectorAll('.class-item.selected').forEach(el => el.classList.remove('selected'));

            const targetNode = nodes.find(n => n.name === name);
            if (!targetNode) return;

            const sidebarItem = document.querySelector(`.class-item[data-name="${name}"]`);
            if (sidebarItem) sidebarItem.classList.add('selected');

            const connectedNodes = new Set([name]);
            allLinks.forEach(l => {
                const sourceName = typeof l.source === 'object' ? l.source.name : nodes[l.source].name;
                const targetName = typeof l.target === 'object' ? l.target.name : nodes[l.target].name;
                if (sourceName === name) connectedNodes.add(targetName);
                if (targetName === name) connectedNodes.add(sourceName);
            });

            node.classed('highlighted', d => d.name === name);
            node.classed('dimmed', d => !connectedNodes.has(d.name));

            link.classed('highlighted', d => {
                const sn = typeof d.source === 'object' ? d.source.name : nodes[d.source].name;
                const tn = typeof d.target === 'object' ? d.target.name : nodes[d.target].name;
                return sn === name || tn === name;
            });
            link.classed('dimmed', d => {
                const sn = typeof d.source === 'object' ? d.source.name : nodes[d.source].name;
                const tn = typeof d.target === 'object' ? d.target.name : nodes[d.target].name;
                return sn !== name && tn !== name;
            });

            // Pan to node
            const width = document.getElementById('graph').clientWidth;
            const height = document.getElementById('graph').clientHeight;
            const transform = d3.zoomIdentity.translate(width/2 - targetNode.x, height/2 - targetNode.y);
            svg.transition().duration(500).call(zoom.transform, transform);
        }

        function clearSelection() {
            selectedNode = null;
            document.querySelectorAll('.class-item.selected').forEach(el => el.classList.remove('selected'));
            node.classed('highlighted', false).classed('dimmed', false);
            link.classed('highlighted', false).classed('dimmed', false);
        }

        function resetZoom() {
            svg.transition().duration(500).call(zoom.transform, d3.zoomIdentity);
        }

        function toggleLabels() {
            showLabels = !showLabels;
            labels.style('display', showLabels ? 'block' : 'none');
        }

        function toggleRelType(type) {
            visibleRelTypes[type] = !visibleRelTypes[type];
            document.getElementById(`btn-${type}`).classList.toggle('active', visibleRelTypes[type]);
            updateLinkVisibility();
        }

        function updateLinkVisibility() {
            link.style('display', d => visibleRelTypes[d.type] ? 'block' : 'none');
        }

        function releaseAllNodes() {
            nodes.forEach(n => { n.fx = null; n.fy = null; });
            simulation.alpha(0.3).restart();
        }

        function toggleAutoLayout() {
            autoLayoutMode = !autoLayoutMode;
            document.getElementById('btn-auto-layout').classList.toggle('active', autoLayoutMode);
            if (autoLayoutMode) {
                applyAutoLayout();
            }
        }

        function applyAutoLayout() {
            // Calculate layout positions that minimize edge crossings
            const width = document.getElementById('graph').clientWidth;
            const height = document.getElementById('graph').clientHeight;

            // Group nodes by package
            const packages = ['contracts', 'modular', 'tui'];
            const packageNodes = {};
            packages.forEach(pkg => {
                packageNodes[pkg] = nodes.filter(n => n.module === pkg);
            });

            // Build adjacency for layout
            const adjacency = {};
            nodes.forEach(n => { adjacency[n.name] = { in: [], out: [], cross: [] }; });
            allLinks.forEach(l => {
                const sourceName = typeof l.source === 'object' ? l.source.name : nodes[l.source].name;
                const targetName = typeof l.target === 'object' ? l.target.name : nodes[l.target].name;
                const sourceNode = nodes.find(n => n.name === sourceName);
                const targetNode = nodes.find(n => n.name === targetName);
                if (sourceNode && targetNode) {
                    if (sourceNode.module === targetNode.module) {
                        adjacency[sourceName].out.push(targetName);
                        adjacency[targetName].in.push(sourceName);
                    } else {
                        adjacency[sourceName].cross.push(targetName);
                        adjacency[targetName].cross.push(sourceName);
                    }
                }
            });

            // For each package, sort nodes to minimize internal crossings
            // Use topological-ish sort based on inheritance
            packages.forEach(pkg => {
                const pkgNodes = packageNodes[pkg];
                if (pkgNodes.length === 0) return;

                // Find base classes (no incoming inheritance within package)
                const sorted = [];
                const visited = new Set();

                function visit(nodeName) {
                    if (visited.has(nodeName)) return;
                    visited.add(nodeName);
                    // Visit parents first
                    adjacency[nodeName].in.forEach(parent => {
                        const parentNode = nodes.find(n => n.name === parent);
                        if (parentNode && parentNode.module === pkg) {
                            visit(parent);
                        }
                    });
                    sorted.push(nodeName);
                }

                pkgNodes.forEach(n => visit(n.name));

                // Position nodes in a grid-like layout within package zone
                const cols = Math.ceil(Math.sqrt(pkgNodes.length));
                const rows = Math.ceil(pkgNodes.length / cols);
                const cellWidth = 120;
                const cellHeight = 80;

                // Package zones - spread across width
                const pkgIndex = packages.indexOf(pkg);
                const pkgCenterX = (pkgIndex + 0.5) * (width / 3);
                const pkgCenterY = height / 2;

                sorted.forEach((name, i) => {
                    const node = nodes.find(n => n.name === name);
                    if (!node) return;
                    const col = i % cols;
                    const row = Math.floor(i / cols);
                    const gridWidth = cols * cellWidth;
                    const gridHeight = rows * cellHeight;

                    node.x = pkgCenterX - gridWidth/2 + col * cellWidth + cellWidth/2;
                    node.y = pkgCenterY - gridHeight/2 + row * cellHeight + cellHeight/2;
                    node.fx = node.x;
                    node.fy = node.y;
                });
            });

            // Now optimize cross-package nodes to reduce edge crossings
            // Move nodes with cross-package connections closer to edges
            packages.forEach(pkg => {
                const pkgNodes = packageNodes[pkg];
                const pkgIndex = packages.indexOf(pkg);

                pkgNodes.forEach(n => {
                    const crossLinks = adjacency[n.name].cross;
                    if (crossLinks.length > 0) {
                        // Calculate average x of connected nodes in other packages
                        let avgX = 0;
                        let count = 0;
                        crossLinks.forEach(targetName => {
                            const target = nodes.find(nd => nd.name === targetName);
                            if (target && target.module !== pkg) {
                                avgX += target.x || 0;
                                count++;
                            }
                        });

                        if (count > 0) {
                            avgX /= count;
                            // Nudge node towards the side facing connected packages
                            const pkgCenterX = (pkgIndex + 0.5) * (width / 3);
                            if (avgX < n.x) {
                                n.x -= 30; // Move left towards left packages
                            } else if (avgX > n.x) {
                                n.x += 30; // Move right towards right packages
                            }
                            n.fx = n.x;
                        }
                    }
                });
            });

            // Update simulation
            simulation.alpha(0.5).restart();
            setTimeout(() => {
                simulation.alpha(0);
            }, 1000);
        }

        async function refreshAnalysis() {
            const btn = document.getElementById('refresh-btn');
            btn.disabled = true;
            btn.textContent = 'Analyzing...';

            try {
                const response = await fetch('/api/analyze');
                const data = await response.json();
                classData = data.classes;
                relationshipData = data.relationships;
                stats = data.stats;
                initGraph();
            } catch (error) {
                alert('Analysis failed: ' + error.message);
            } finally {
                btn.disabled = false;
                btn.textContent = 'Refresh Analysis';
            }
        }

        document.getElementById('search').oninput = (e) => {
            const query = e.target.value.toLowerCase();
            document.querySelectorAll('.class-item').forEach(item => {
                item.style.display = item.dataset.name.toLowerCase().includes(query) ? 'flex' : 'none';
            });
        };

        initGraph();
    </script>
</body>
</html>
'''


class AnalysisHandler(SimpleHTTPRequestHandler):
    """HTTP request handler for the analysis server"""

    def __init__(self, *args, analysis_paths=None, **kwargs):
        self.analysis_paths = analysis_paths or []
        super().__init__(*args, **kwargs)

    def do_GET(self):
        parsed_path = urlparse(self.path)

        if parsed_path.path == '/' or parsed_path.path == '/index.html':
            self.serve_diagram()
        elif parsed_path.path == '/api/analyze':
            self.serve_analysis()
        else:
            self.send_error(404, 'Not Found')

    def serve_diagram(self):
        """Serve the main diagram page with fresh analysis"""
        try:
            data = analyze_codebase(self.analysis_paths)

            html = HTML_TEMPLATE
            html = html.replace('__CLASS_DATA__', json.dumps(data['classes']))
            html = html.replace('__RELATIONSHIP_DATA__', json.dumps(data['relationships']))
            html = html.replace('__STATS__', json.dumps(data['stats']))

            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(html.encode('utf-8'))

        except Exception as e:
            self.send_error(500, f'Analysis failed: {str(e)}')

    def serve_analysis(self):
        """Serve just the analysis data as JSON"""
        try:
            data = analyze_codebase(self.analysis_paths)

            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(data).encode('utf-8'))

        except Exception as e:
            self.send_response(500)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'error': str(e)}).encode('utf-8'))


def run_server(host: str = 'localhost', port: int = 8080, paths: list = None):
    """Start the analysis server"""
    if paths is None:
        root_dir = os.path.dirname(script_dir)
        paths = [
            os.path.join(root_dir, 'contracts'),
            os.path.join(root_dir, 'modular'),
            os.path.join(root_dir, 'tui')
        ]

    def handler(*args, **kwargs):
        return AnalysisHandler(*args, analysis_paths=paths, **kwargs)

    server = HTTPServer((host, port), handler)

    print(f"Class Relationship Analysis Server")
    print(f"=" * 40)
    print(f"Analyzing paths:")
    for p in paths:
        print(f"  - {p}")
    print(f"=" * 40)
    print(f"Server running at http://{host}:{port}")
    print(f"Press Ctrl+C to stop")
    print()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.shutdown()


def main():
    parser = argparse.ArgumentParser(description='Class Relationship Analysis Server')
    parser.add_argument('--host', default='localhost', help='Host to bind to')
    parser.add_argument('--port', '-p', type=int, default=8080, help='Port to listen on')
    parser.add_argument('--paths', nargs='+', help='Paths to analyze')

    args = parser.parse_args()

    paths = args.paths
    if not paths:
        root_dir = os.path.dirname(script_dir)
        paths = [
            os.path.join(root_dir, 'contracts'),
            os.path.join(root_dir, 'modular'),
            os.path.join(root_dir, 'tui')
        ]

    run_server(host=args.host, port=args.port, paths=paths)


if __name__ == '__main__':
    main()
