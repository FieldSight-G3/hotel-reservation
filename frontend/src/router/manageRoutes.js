/**
 * Hotel Manager screens for the room catalog (#10). Managers and Admins only; the guard sends
 * anyone else to `forbidden`, and the API refuses their changes anyway.
 * @type {import('vue-router').RouteRecordRaw[]}
 */
export const manageRoutes = [
  {
    path: '/manage/rooms',
    name: 'manage-rooms',
    component: () => import('@/views/manage/ManageRoomsView.vue'),
    meta: { role: 'Manager', title: 'Rooms' },
  },
  {
    path: '/manage/room-types',
    name: 'manage-room-types',
    component: () => import('@/views/manage/ManageRoomTypesView.vue'),
    meta: { role: 'Manager', title: 'Room types' },
  },
  {
    path: '/manage/amenities',
    name: 'manage-amenities',
    component: () => import('@/views/manage/ManageAmenitiesView.vue'),
    meta: { role: 'Manager', title: 'Amenities' },
  },
]
