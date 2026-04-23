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

However, changes made outside of the container (as in, in your IDE) aren't reflected in the container, meaning that you'll need to rebuild the container images to get frontend changes to propagate to the container.

## Entry Points
 * The highest-level entry point is in [index.tsx](./src/index.tsx).
 * The primary React app entry point/component is in [App.tsx](./src/App/App.tsx)
 * The API access types are defined in [API.tsx](./src/API/API.tsx), and the implementations (mock and real) are defined in [APIImpl.tsx](./src/API/APIImpl.tsx). Note that the implementation that gets compiled depends on the build configuration (thanks to Webpack's `Define` plugin).

 ## Components Overview and Breakdown

 There are five primary React components that drive the frontend:
 1. **Chat Sidebar**: A vertical sidebar that comes in from the right side of the screen; it displays all chats that the user has made. **(TODO link to breakdown sections after file links)**
     * Component file: [ChatSidebar.tsx](./src/App/ChatSidebar/ChatSidebar.tsx)
 2. **Map**: OpenLayers-driven map that also handles rendering markers, lines, zones, and marker popups. All other components are overlaid on top of the Map.
     * Component file: [MapView.tsx](./src/App/Map/MapView.tsx)
 3. **Navigation Sidebar**: A vertical sidebar that comes in from the left side of the screen; it contains the Route Planner, which lets users plot a route that's composed of markers connected by lines.
     * Component file: [NavigationSidebar.tsx](./src/App/NavigationSidebar/NavigationSidebar.tsx)
 4. **Onboarding Snackbar**: A snackbar (closeable popover) that includes basic usage information.
     * Component file: [OnboardingSnackbar.tsx](./src/App/Onboarding/OnboardingSnackbar.tsx)
 5. **Overlay**: Includes buttons to open/close the sidebars, as well as inputs to enter MGRS coordinates to pan to and ask questions about. It also includes an `Autocomplete` (dropdown with search capability) for switching between routes.
     * Component file: [Overlay.tsx](./src/App/Overlay/Overlay.tsx)

 Rather than using React State **(TODO goto design decisions section, gotchas)**, these components are backed by data stores.

 * Data stores allow for global, synchronous access to shared state between components.
 * All data stores are classes that inherit from [DataStoreBase](./src/App/DataStore.tsx) and are accessible from the `AppState` global variable.
 * [DataStoreBase](./src/App/DataStore.tsx) subclasses must provide an object type, as a template parameter, that specifies the shape of the shared state.
 * Current [DataStoreBase](./src/App/DataStore.tsx) subclasses:
     * [ChatDataStore.tsx](./src/App/ChatSidebar/ChatDataStore.tsx): contains chat data
     * [NavigationDataStore.tsx](./src/App/NavigationSidebar/NavigationDataStore.tsx): contains route data
     * [MapDataStore.tsx](./src/App/Map/MapDataStore.tsx): contains map data

### Chat Sidebar
* Utilizes the custom [Sidebar](./src/MiscElements/Sidebar.tsx) component to show all chats, facilate chat functionality, and export chat data.
* Has two subcomponents that conditionally render, [ChatList](./src/App/ChatSidebar/ChatList.tsx) and [ChatView](./src/App/ChatSidebar/ChatView.tsx).
    * **TODO after changes are made**
* Component file: [ChatSidebar.tsx](./src/App/ChatSidebar/ChatSidebar.tsx)
* Data Store file: [ChatDataStore.tsx](./src/App/ChatSidebar/ChatDataStore.tsx)

### Map
**Chris TODO**

### Navigation Sidebar
* Utilizes the custom [Sidebar](./src/MiscElements/Sidebar.tsx) component to add Route Planner functionality, which is currently the only subcomponent (located at [RoutePlanner.tsx](./src/App/NavigationSidebar/RoutePlanner/RoutePlanner.tsx)), and exporting route/marker data.
* The Route Planner renders a list of [Routes](./src/App/NavigationSidebar/NavigationDataStore.tsx#L6), and facilitates renaming routes (by double clicking the name, which is an [EditableTypography](./src/MiscElements/EditableTypography.tsx)), removing routes, panning a route into view, and selecting the current route to show on the map.
* Route Planner subcomponents include:
    * [NewRouteDialog](./src/App/NavigationSidebar/RoutePlanner/NewRouteDialog.tsx): A MUI `Dialog` that prompts the user to create and name the new route.
        * **Route names must be unique!**
    * [RPMarker](./src/App/NavigationSidebar/RoutePlanner/RPMarker.tsx): A single [Route](./src/App/NavigationSidebar/NavigationDataStore.tsx#L6) is rendered in the sidebar as a list of these components. They effectively render a `MarkerData` (**TODO link to MarkerData with line number**) as a list item, and facilitate panning to the marker's location, renaming the marker (by double clicking the name, which is an [EditableTypography](./src/MiscElements/EditableTypography.tsx)), and deleting the marker.
* Component file: [NavigationSidebar.tsx](./src/App/NavigationSidebar/NavigationSidebar.tsx)
* Data Store file: [NavigationDataStore.tsx](./src/App/NavigationSidebar/NavigationDataStore.tsx)

### Onboarding Snackbar
* Currently, it's a very simple MUI `Snackbar` that renders markdown describing how to use the app.
* Component file: [OnboardingSnackbar.tsx](./src/App/Onboarding/OnboardingSnackbar.tsx)

### Overlay