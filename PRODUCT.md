# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
The owner, an interior architect in India, working inside SketchUp. Clients often watch the screen during meetings while the
owner drafts plans, changes designs in words and shows options. The panel has to work for the designer at speed and read
well for a client looking over their shoulder.

## Product Purpose
ARCHITECT AI turns a client brief, a drawing or plain words into a real, rule-checked house in SketchUp: drafted plans and
options, interior design per room, furniture, drawings, quantities, budget, renders, and a design competition in which
different plans critique each other and a jury picks one. Success: the owner reaches a buildable, checked design faster
than by hand, and the client understands and trusts what they see.

## Positioning
Everything is measured and checked against the owner's own rules (NBC India, owner dimensions, Vastu, construction brief);
the app says plainly what it has not checked or scored. Real 3D geometry in SketchUp, never a picture pasted on a model.

## Operating Context
A docked SketchUp HtmlDialog (Chromium) beside the model viewport, often a narrow column; a local Python engine does the
work through jobs with progress; local and connected AI models; the owner's drawings (DWG/PDF) are read-only sources.

## Capabilities and Constraints
Existing panel: extension/architect_ai/ui/panel.html, panel.css, panel.js (about 6,600 lines, dark and light themes, many
tabs). Every existing id, button, label and workflow must keep working; tests drive the panel by id. Units in millimetres.
No network fonts or assets are guaranteed inside SketchUp.

## Brand Commitments
Name: ARCHITECT AI. Owner's voice: plain, honest, no inflated claims; scores and checks reported as they are.

## Evidence on Hand
Real engine output (plans, competition records, quantities, renders) produced by the app. No testimonials, customers or
benchmarks against competitors exist; none may be invented.

## Product Principles
1. Every number is measured or checked; anything unverified says so.
2. The designer's speed comes first; the client's understanding a close second.
3. Nothing changes the model without a preview or a clear undo.
4. Fun lives in feedback and craft, never at the cost of finding a button.

## Accessibility & Inclusion
Keyboard focus visible; motion respects prefers-reduced-motion; text contrast WCAG AA in both themes.
