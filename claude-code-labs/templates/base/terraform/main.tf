terraform {
  required_version = ">= 1.5"
}

module "events_queue" {
  source = "./modules/queue"
  name   = "kiwi-parcel-events"
}
