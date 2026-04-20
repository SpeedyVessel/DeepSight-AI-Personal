// Generates an object with relevant data from the MarkerData indicated by the markerId.
export function flattenMarker(markerId: string) {
    const marker = AppState.MapData.getMarker(markerId);
    if(!marker) throw new Error(`No marker found with ID ${markerId}`);

    return {
        id: markerId,
        name: marker.name,
        mgrs: marker.mgrs,
        lat: marker.lat,
        lon: marker.lon,
        routeId: marker.ownerRouteId,
        timestamp: marker.timestamp,
    }
}

// Generates an object with relevant data from the Route indicated by the routeId.
// Automatically populates the markers in the route as flattened marker objects.
export function flattenRoute(routeId: string) {
    const route = AppState.Navigation.getState().routes.find(r => r.routeId === routeId);
    if(!route) throw new Error(`No route found with ID ${routeId}`);
    const markers = AppState.MapData.getMarkersByRouteId(routeId);
    return {
        routeId: route.routeId,
        name: route.routeName,
        markers: markers.map(m => flattenMarker(m.id))
    }
}

// Generates an object with relevant data from the Chat indicated by the chatId.
export function flattenChat(chatId: string) {
    const chat = AppState.Chat.getState().chats.find(c => c.id === chatId);
    if(!chat) throw new Error(`No chat found with ID ${chatId}`);
    return {
        id: chat.id,
        name: chat.name,
        messages: chat.messages,
        linkedId: chat.linkedId,
        isForRoute: !!chat.isForRoute
    }
}