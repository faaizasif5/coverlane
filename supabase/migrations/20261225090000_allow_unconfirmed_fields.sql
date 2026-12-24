-- A value that was read, but that nothing else on the certificate confirms (ADR 26). A person has
-- to compare it. Its place on the page is not always known.
alter table app.extracted_fields
  drop constraint extracted_fields_status_check,
  drop constraint extracted_fields_check,
  add constraint extracted_fields_status_check
    check (status in ('found', 'unconfirmed', 'missing', 'unclear')),
  add constraint extracted_fields_value_check
    check ((value is not null) = (status in ('found', 'unconfirmed'))),
  -- All of its place or nothing, and never a place without a value.
  add constraint extracted_fields_place_check
    check (case num_nonnulls(quote, page, box_left, box_top, box_right, box_bottom)
      when 6 then value is not null
      when 0 then status <> 'found'
      else false
    end);
