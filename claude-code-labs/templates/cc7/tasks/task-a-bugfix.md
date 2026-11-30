# Task A: crash on rural parcels

Support reports this error when tracking parcel KP100002:

```
TypeError: Cannot read properties of undefined (reading 'toUpperCase')
    at formatSuburb (src/api/parcels.ts:14:34)
    at deliveryLabel (src/api/parcels.ts:20:42)
    at handler (src/server.ts:51:12)
```

Rural parcels have no suburb recorded. The label should fall back to "RURAL DELIVERY".
