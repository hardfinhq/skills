# Assets

Read `hardfin-cli`'s `references/assets.md` for the asset data model.

## Serials

- When the files hold more than one identifier for each unit, such as the organization's own asset tag, a
  manufacturer or contract manufacturer serial, a MAC address or an IMEI, which one becomes the serial is the
  user's decision. Ask in the plan, never choose silently. Name each candidate column with a few of its values, how
  many rows it fills and whether its values repeat, and propose one
- Propose the organization's own identifier when it has one, because its people find, ship and service a unit by
  that number. Propose the manufacturer serial when the organization has no identifiers of its own. Read the values
  as well as the headers: an export can put asset tags under `Serial` and manufacturer serials under `Tag`
- The first load into an organization that holds no assets decides what a serial means there for every later load.
  Ask even when one candidate looks obvious, and say in the question that the choice carries forward. When the
  organization already holds assets, read a few of their serials and propose the identifier they use; a file whose
  identifiers do not match that convention is a question
- A candidate missing on some units, or repeated across units, cannot be the serial for those rows, because every
  asset needs a serial and a serial is unique across the organization. Name those rows in the question, and give the
  count for each choice
- The identifiers not chosen are item fields on the asset's item, with each unit's value set on the asset; see
  "Identifiers as item fields" below
- A row with no identifier of the unit, only placeholders such as `TBD`, `N/A`, `?` or blanks, is left out of the
  load and reported by file, tab and row
- A value in the serial column that is not one unit's serial is a question, naming its rows. Never load it as the
  serial. Three shapes give it away:
  - The same value on the rows of several units, which is a product code such as a GTIN
  - A run of small counters such as `1`, `2`, `3` that numbers the rows
  - A formula
- Serials of one product that all stop at the same length, such as every unit's serial at exactly ten characters
  while the product's labels run longer, can be cut by a legacy system's field width. Ask for the full serials,
  naming the rows, before loading any of them
- A MAC address in the serial column, such as `A4:5E:60:C2:19:8B`, can be a networked device's real serial. Load it as
  written when it is the row's only identifier; beside another, it is one of the candidates above
- The same serial on two rows is either one unit entered twice or a collision to ask about; see `identity.md`
- Read serials as stored and repair what Excel did, as `source-files.md` describes
- A full barcode string in the serial column, such as a GS1 string `(01)…(21)K7Q2210(17)…`, holds the serial after
  `(21)`; the product code and dates are not the serial
- Quantities, parents and net book values are reported, or kept in the description where they help, never forced
  into another field

## Identifiers as item fields

- Each identifier is its own field with a plain label, such as "Manufacturer serial", "IMEI" or "MAC address". Never
  combine several identifiers in one field, and never put them in the description
- Item fields exist only on device items. An item the organization already holds can have fields: read each such item
  with `hardfin item get <item key>`, or the connector's `get_item` with `itemKey`, before planning its fields. Its
  `fields` list gives each field's `id`, `key`, `label`, `type`, `section` and `order`. A field whose label matches an
  identifier is reused, and its ID goes in the ledger. A matching field whose `type` is not `TEXT` is a question,
  because its values must take that type. A field whose label is close but not the same, such as "Mfr serial" for
  "Manufacturer serial", is a question
- Create each field the item lacks after the items load and before any asset, with `hardfin item field create <item
  key> --field-type TEXT --label <label> --order <n> --section 0`, numbering `--order` after any field the item
  already has in section 0. `TEXT` keeps leading zeros and long digit strings as written. Record each field's ID in
  the ledger, and check the ledger before each create, so a rerun reuses it. Labels are unique within an item, so a
  create refused for its label means the field exists: read the item again and reuse it. An asset whose field could
  not be created or found is reported with its values not set
- `hardfin asset create` takes no field values. Set them right after each asset's create with `hardfin asset update
  <asset key> --metadata fieldId=<field ID>,value=<value>`, one `--metadata` per field. A blank identifier is left
  unset. A failed update is a failure to rerun as an update, never a second create
- With the connector, find the tools that create an item field and set an asset's field values in its tool list, and
  check whether `list_asset_import_columns` lists the item's fields. If it offers neither, ask in the plan whether to
  load the identifiers with the CLI or leave them out
- The plan lists each field to create and each existing field to reuse, with its item, label and source column, and
  how many assets carry a value

## Status and lifecycle

- Map statuses as `values.md` describes; a blank or two-way status is a question, because Hardfin would default a
  missing status to functional
- A unit the files say is scrapped, retired or disposed of is created and then scrapped with its scrap date, as
  `hardfin-cli`'s `references/assets.md` describes. Without an exact date, ask for one
- A loaner or demo unit, a unit at a customer's site, or one with a customer named on its row, gets that location,
  never an owner, unless the files say it was sold

## Item, location and cost

- An asset's item cannot be changed after it is created, so check each row's item against the plan and the user's
  answers before its create
- Every asset's item must be in the items table and its location in the locations table; a missing one is added to
  that table and listed in the plan, never guessed from a similar name
- A location blank under a filled one in a grouped list is "same as above"; see `source-files.md`
- A foreign cost stays in its currency, never converted; see `hardfin-cli`'s `references/assets.md`

## Before the full load

Load one asset, read it back with `get` or the connector's `get_asset` with `assetKey`,
and compare every field sent, including cost, currency, dates and item field values, with what came back.
