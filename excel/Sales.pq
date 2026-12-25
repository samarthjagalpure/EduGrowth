(file as text) as table =>
let
    Rows = Csv.Document(File.Contents(file), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Rows, [PromoteAllScalars=true]),
    Selected = Table.SelectColumns(Headers, {"lead_gen_source","cycle","conversion","early","response_days"}),
    Typed = Table.TransformColumnTypes(Selected, {{"cycle", Int64.Type}, {"conversion", Int64.Type}, {"early", Int64.Type}, {"response_days", type number}}, "en-US"),
    Counts = Table.Group(Typed, {"cycle","lead_gen_source"}, {{"Assigned", each Table.RowCount(_), Int64.Type}, {"Converted", each List.Sum([conversion]), Int64.Type}, {"Day 10", each List.Sum([early]), Int64.Type}})
in Counts
