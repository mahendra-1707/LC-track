from alembic import op
revision = "badd11070001"
down_revision = "8158feff36b0"
branch_labels = None
depends_on = None

def upgrade():
    op.execute("""CREATE TABLE mapped_road_segments (
        osm_way bigint NOT NULL, first_node bigint NOT NULL, last_node bigint NOT NULL,
        name text NOT NULL, direction text NOT NULL, geom geometry(LineString,4326) NOT NULL,
        PRIMARY KEY(osm_way,first_node,last_node))""")
    op.execute("CREATE INDEX mapped_roads_geom ON mapped_road_segments USING gist(geom)")

def downgrade():
    op.drop_table("mapped_road_segments")
