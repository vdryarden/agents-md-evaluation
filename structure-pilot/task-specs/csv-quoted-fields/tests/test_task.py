from conftest import Stockroom

TRICKY = [
    ("MUG-02", "Mug, large", "14.00"),
    ("TEA-02", 'The "best" tea', "8.25"),
    ("SET-01", 'Gift set "deluxe", boxed', "99.99"),
]

FIELDS = ("sku", "name", "price", "weight_g", "category", "tax_class")


def _catalog(sr):
    return [{k: p[k] for k in FIELDS} for p in sr.run("product", "list")]


def test_correct_export_import_round_trip(shop, tmp_path):
    for sku, name, price in TRICKY:
        shop.run("product", "add", sku, "--name", name, "--price", price, "--weight", "120", "--category", "gifts")
    csv_path = tmp_path / "products.csv"
    shop.run("product", "export", "-o", csv_path)
    other = Stockroom(tmp_path / "other.json")
    other.run("init", json_output=False)
    result = other.run("product", "import", csv_path)
    assert result["errors"] == []
    assert sorted(result["added"]) == sorted(p["sku"] for p in _catalog(shop))
    assert _catalog(other) == _catalog(shop)


def test_correct_spreadsheet_style_csv(sr, tmp_path):
    csv_path = tmp_path / "sheet.csv"
    csv_path.write_text(
        'sku,name,price,weight_g,category,tax_class\n'
        '"BAG-01","Tote bag, canvas","5.50","90","Bags",""\n'
        'CUP-01,"Cup ""espresso""",2.00,80,kitchen,standard\n'
        'BAD-01,"Broken, row",not-a-price,1,x,standard\n'
    )
    result = sr.run("product", "import", csv_path)
    assert result["added"] == ["BAG-01", "CUP-01"]
    assert [e["line"] for e in result["errors"]] == [4]
    bag = sr.run("product", "show", "BAG-01")
    assert (bag["name"], bag["price"], bag["weight_g"], bag["category"], bag["tax_class"]) == (
        "Tote bag, canvas", 550, 90, "bags", "standard")
    assert sr.run("product", "show", "CUP-01")["name"] == 'Cup "espresso"'


def test_correct_update_existing_with_quotes(shop, tmp_path):
    csv_path = tmp_path / "upd.csv"
    csv_path.write_text('sku,name,price,weight_g,category,tax_class\nMUG-01,"Coffee mug, blue",13.00,350,kitchen,standard\n')
    result = shop.run("product", "import", csv_path, "--update")
    assert result["updated"] == ["MUG-01"] and result["errors"] == []
    assert shop.run("product", "show", "MUG-01")["name"] == "Coffee mug, blue"
