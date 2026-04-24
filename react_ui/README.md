# React UI Frontend

All UI code lives in this module.
Important libraries include:
* React: UI framework
* TypeScript: Strongly-typed JavaScript
* OpenLayers: Map library
* Material UI (MUI): Component library
* React-Markdown: Markdown rendering library
* mgrs: MGRS utility library
* Webpack: Primary bundler/compiler
* Babel: Compiles React files

## Build Instructions

To build the frontend as a **standalone** application (not in the Docker environment):
1. Run `npm install` in this directory to install dependencies.
2. Run `npm run {Configuration}` in this directory. `Configuration` options:
    * `dev`: Bundles and serves the UI on http://localhost:5173/. This is recommended for pure UI development, since you don't have to deal with Docker and you get hot reloading on file saves. It uses a mock API implementation instead of the real one used in the Docker environment.
    * `build`: Bundles and outputs final JavaScript/CSS files into a created `out` directory with the Webpack build mode set to `production`, which may enable further optimization and tree shaking. Note that this may include source maps.
    * `containerDev`: Similar to `dev`, but uses the real API implementation. The Docker configuration automatically chooses this option. Don't expect the frontend to run properly if the API isn't available on the current network.
    * `containerStart`: Similar to `containerDev`, but with the Webpack build mode set to `production`. This may also include source maps.

To build the frontend with the rest of DeepSight AI, simply run a Docker profile that includes the UI (such as `full`). It automatically builds the frontend with `npm run containerDev`. You can access the frontend on the same port at http://localhost:5173/.

However, changes made outside of the container (as in, in your IDE) aren't reflected in the container, meaning that you'll need to restart or rebuild the container to get frontend changes to propagate.

## Entry Points
 * The highest-level entry point is in [index.tsx](./src/index.tsx).
 * The primary React app entry point/component is in [App.tsx](./src/App/App.tsx)
 * The API access types are defined in [API.tsx](./src/API/API.tsx), and the implementations (mock and real) are defined in [APIImpl.tsx](./src/API/APIImpl.tsx). Note that the implementation that gets compiled depends on the build configuration (thanks to Webpack's `Define` plugin).

 ## Components Overview and Breakdown

 There are five primary React components that drive the frontend:
 1. **Chat Sidebar**: A vertical sidebar that comes in from the right side of the screen; it displays all chats that the user has made.
     * Component file: [ChatSidebar.tsx](./src/App/ChatSidebar/ChatSidebar.tsx)
     * [More Info](#chat-sidebar)
 2. **Map**: OpenLayers-driven map that also handles rendering markers, lines, zones, and marker popups. All other components are overlaid on top of the Map.
     * Component file: [MapView.tsx](./src/App/Map/MapView.tsx)
     * [More Info](#map)
 3. **Navigation Sidebar**: A vertical sidebar that comes in from the left side of the screen; it contains the Route Planner, which lets users plot a route that's composed of markers connected by lines.
     * Component file: [NavigationSidebar.tsx](./src/App/NavigationSidebar/NavigationSidebar.tsx)
     * [More Info](#navigation-sidebar)
 4. **Onboarding Snackbar**: A snackbar (closeable popover) that includes basic usage information.
     * Component file: [OnboardingSnackbar.tsx](./src/App/Onboarding/OnboardingSnackbar.tsx)
     * [More Info](#onboarding-snackbar)
 5. **Overlay**: Includes buttons to open/close the sidebars, as well as inputs to enter MGRS coordinates to pan to and ask questions about. It also includes an `Autocomplete` (dropdown with search capability) for switching between routes.
     * Component file: [Overlay.tsx](./src/App/Overlay/Overlay.tsx)
     * [More Info](#overlay)

 Rather than using React State **(TODO goto design decisions section, gotchas)**, these components are backed by data stores.

 * Data stores allow for global, synchronous access to shared state between components.
 * All data stores are classes that inherit from [DataStoreBase](./src/App/DataStore.tsx) and are accessible from the `AppState` global variable.
 * [DataStoreBase](./src/App/DataStore.tsx) subclasses must provide an object type, as a template parameter, that specifies the shape of the shared state.
 * Current [DataStoreBase](./src/App/DataStore.tsx) subclasses:
     * [ChatDataStore.tsx](./src/App/ChatSidebar/ChatDataStore.tsx): contains chat data
     * [NavigationDataStore.tsx](./src/App/NavigationSidebar/NavigationDataStore.tsx): contains route data
     * [MapDataStore.tsx](./src/App/Map/MapDataStore.tsx): contains map data

### Chat Sidebar
* [ChatSidebar](./src/App/ChatSidebar/ChatSidebar.tsx) utilizes the custom [Sidebar](./src/MiscElements/Sidebar.tsx) component to show all chats, facilate chat functionality, and export chat data.
* [ChatSidebar](./src/App/ChatSidebar/ChatSidebar.tsx) subcomponents are reusable across the app and include:
    * [ChatList](./src/App/ChatSidebar/ChatList.tsx): lists all chats, potentially scoped to a marker.
    * [ChatView](./src/App/ChatSidebar/ChatView.tsx): view for a specific chat; this is where the user can send messages and see LLM responses.
    * [ChatTitle](./src/App/ChatSidebar/ChatSidebar.tsx): title for the chat; differs based on whether it's for a [ChatList](./src/App/ChatSidebar/ChatList.tsx) or [ChatView](./src/App/ChatSidebar/ChatView.tsx), and if the [ChatList](./src/App/ChatSidebar/ChatList.tsx) is scoped to a particular marker.
* Component file: [ChatSidebar.tsx](./src/App/ChatSidebar/ChatSidebar.tsx)
* Data Store file: [ChatDataStore.tsx](./src/App/ChatSidebar/ChatDataStore.tsx)

### Map
* OpenLayers is a map library/API used in this project. It allows the program to:
   * Render base map + vector layers
   * Add/select/remove markers
   * Draw lines between markers
   * Render zone/heatmap overlays
   * Consume camera commands (`goTo`, `goToFeatureGroup`)
* This module also contains a marker popup with weather/chat integration
* Map module renders the interactive map and keeps the map features (markers, lines, and zones) synchronized with app state
* MapDataStore is the source of truth for the map domain state
* Core files:
   * [MapView.tsx](./src/App/Map/MapView.tsx): top-level map wrapper
   * [OpenLayersTest.tsx](./src/App/Map/OpenLayersTest.tsx): orchestration component for map lifecycle + wiring
   * [MapDataStore.tsx](./src/App/Map/MapDataStore.tsx): map state, commands, and map events
   * [types.ts](./src/App/Map/types.ts): map-specific feature/event/type contracts
   * [index.tsx](./src/App/Map/index.tsx): map module exports
* Hooks:
   * [useMapInitialization.ts](./src/App/Map/hooks/useMapInitialization.ts): creates map instance, layers, overlays, and interaction handlers
   * [useFeatureSync.ts](./src/App/Map/hooks/useFeatureSync.ts): reconciles store entities to OpenLayers features (add/update/prune)
   * [useLayerVisibility.ts](./src/App/Map/hooks/useLayerVisibility.ts): applies UI visibility toggles to layers
   * [useGoToRequest.ts](./src/App/Map/hooks/useGoToRequest.ts): consumes `goTo` / `goToFeatureGroup` camera requests
* Components:
  * [MarkerPopup.tsx](./src/App/Map/components/MarkerPopup.tsx): marker popup UI (weather/chat tabs and marker-scoped actions)
* Utilities:
  * [openLayersHelpers.ts](./src/App/Map/utils/openLayersHelpers.ts): shared map constants, style builders, and helper utilities

### Navigation Sidebar
* Utilizes the custom [Sidebar](./src/MiscElements/Sidebar.tsx) component to add [RoutePlanner](./src/App/NavigationSidebar/RoutePlanner/RoutePlanner.tsx) functionality, which is currently the only subcomponent, and exporting route/marker data.
* The [RoutePlanner](./src/App/NavigationSidebar/RoutePlanner/RoutePlanner.tsx) renders a list of [Routes](./src/App/NavigationSidebar/NavigationDataStore.tsx#L6), and facilitates:
    * Renaming routes (by double clicking the name, which is an [EditableTypography](./src/MiscElements/EditableTypography.tsx))
    * Removing routes
    * Panning a route into view
    * Selecting the current route to show on the map
    * Evaluating routes (see [applyRouteAnalysisToChat](./src/App/ChatSidebar/ChatDataStore.tsx#L158) for implementation)
* [RoutePlanner](./src/App/NavigationSidebar/RoutePlanner/RoutePlanner.tsx) subcomponents:
    * [NewRouteDialog](./src/App/NavigationSidebar/RoutePlanner/NewRouteDialog.tsx): A MUI `Dialog` that prompts the user to create and name the new route.
        * **Route names must be unique!**
    * [RPMarker](./src/App/NavigationSidebar/RoutePlanner/RPMarker.tsx): A single [Route](./src/App/NavigationSidebar/NavigationDataStore.tsx#L6) is rendered in the sidebar as a list of these components. They effectively render a [MarkerData](./src/App/types.ts#L25) as a list item, and facilitate panning to the marker's location, renaming the marker (by double clicking the name, which is an [EditableTypography](./src/MiscElements/EditableTypography.tsx)), and deleting the marker.
* Component file: [NavigationSidebar.tsx](./src/App/NavigationSidebar/NavigationSidebar.tsx)
* Data Store file: [NavigationDataStore.tsx](./src/App/NavigationSidebar/NavigationDataStore.tsx)

### Onboarding Snackbar
* Currently, it's a very simple MUI `Snackbar` that renders markdown describing how to use the app.
* There's also a FAB that's absolutely positioned in the lower left corner to open the snackbar, see [OnboardingFAB.tsx](./src/App/Onboarding/OnboardingFAB.tsx)
* Component file: [OnboardingSnackbar.tsx](./src/App/Onboarding/OnboardingSnackbar.tsx)

### Overlay
* Contains controls to open the sidebars, switch routes, and create chats for a given MGRS coordinate.
* Includes basic validation for MGRS (using the [MGRS helpers](./src/Helpers/MRGS.tsx)) and question length.
* The route switcher `Autocomplete` control stays in sync with the [RoutePlanner](./src/App/NavigationSidebar/RoutePlanner/RoutePlanner.tsx).
* When the user creates a marker or opens a marker popup, the MGRS is autofilled with its coordinates and the ID of the marker is recorded.
* If the MGRS is from manual user input, clicking `Go` or pressing `Enter` will create a new marker.
* Component file: [Overlay.tsx](./src/App/Overlay/Overlay.tsx)